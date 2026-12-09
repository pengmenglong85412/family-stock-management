"""生成剩余模板 - 分析/预测/浪费/菜谱/菜单/导入/设置"""
import os

BASE = r"C:\Users\PENG\Documents\Trae-CN\temp_20261209_01\templates"

def write(path, content):
    full = os.path.join(BASE, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"  ✓ {path}")

def ext(content):
    return "{% extends 'base.html' %}\n{% block title %}{{ self.title() }}{% endblock %}\n{% block content %}" + content + "\n{% endblock %}"

# ============ 数据分析 ============
write("analysis/index.html", ext("""
<div class="page-header">
    <h2>数据分析</h2>
    <p>近 <select onchange="location.href='?days='+this.value" style="border:none;background:transparent;font-weight:600;">
        <option value="7" {% if days==7 %}selected{% endif %}>7</option>
        <option value="30" {% if days==30 %}selected{% endif %}>30</option>
        <option value="90" {% if days==90 %}selected{% endif %}>90</option>
    </select> 天数据统计分析</p>
</div>

<div class="stats-grid">
    <div class="stat-card"><div class="label">消耗记录数</div><div class="value accent">{{ overview.usage_count }}</div></div>
    <div class="stat-card"><div class="label">有消耗物品</div><div class="value">{{ overview.active_items }}</div></div>
    <div class="stat-card"><div class="label">购买支出</div><div class="value">¥{{ overview.purchase_total }}</div></div>
    <div class="stat-card"><div class="label">浪费成本</div><div class="value danger">¥{{ overview.waste_total }}</div></div>
</div>

{% if anomaly_items %}
<div class="alert alert-warning">
    <strong>⚠️ 异常消耗：</strong>
    {% for a in anomaly_items %}
    {{ a.name }} 近7天日均 {{ a.week_daily }} 是近30天 {{ a.month_daily }} 的 {{ a.ratio }} 倍；
    {% endfor %}
</div>
{% endif %}

<div style="display:grid; grid-template-columns: 2fr 1fr; gap:16px;">
    <!-- 消耗趋势 -->
    <div class="card">
        <div class="card-title">每日消耗总量</div>
        <div class="chart-container" style="height:250px;">
            <canvas id="trendChart"></canvas>
        </div>
    </div>

    <!-- 按分类 -->
    <div class="card">
        <div class="card-title">按分类消耗</div>
        {% if category_usage %}
        <table>
            <thead><tr><th>分类</th><th>消耗总量</th></tr></thead>
            <tbody>
                {% for c in category_usage %}
                <tr><td>{{ c.category }}</td><td><strong>{{ c.total_qty }}</strong></td></tr>
                {% endfor %}
            </tbody>
        </table>
        {% endif %}
    </div>
</div>

<!-- 消耗TOP物品 -->
<div class="card">
    <div class="card-title">消耗TOP 20物品</div>
    {% if top_items %}
    <table>
        <thead><tr><th>#</th><th>物品</th><th>总消耗量</th><th>消耗次数</th></tr></thead>
        <tbody>
            {% for item in top_items %}
            <tr>
                <td>{{ loop.index }}</td>
                <td><a href="{{ url_for('items.item_detail', item_id=item.item_id) }}">{{ item.item_name }}</a></td>
                <td><strong>{{ item.total_qty }} {{ item.unit }}</strong></td>
                <td>{{ item.usage_count }}次</td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
    {% endif %}
</div>

{% block scripts %}
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<script>
const trendData = {{ daily_consumption | tojson }};
new Chart(document.getElementById('trendChart'), {
    type: 'line',
    data: {
        labels: trendData.map(d => d.day),
        datasets: [{
            label: '消耗总量',
            data: trendData.map(d => d.total_qty),
            borderColor: '#3b6feb',
            backgroundColor: 'rgba(59,111,235,0.1)',
            fill: true, tension: 0.3, pointRadius: 2
        }]
    },
    options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: { y: { beginAtZero: true } }
    }
});
</script>
{% endblock %}
"""))

# ============ 需求预测 ============
write("prediction/index.html", ext("""
<div class="page-header">
    <h2>需求预测与补货建议</h2>
    <p>基于近30天消耗数据的加权移动平均预测</p>
</div>

<div class="stats-grid">
    <div class="stat-card"><div class="label">需补货物品</div><div class="value danger">{{ need_count }}</div></div>
    <div class="stat-card"><div class="label">预测可靠</div><div class="value success">{{ reliable_count }}</div></div>
    <div class="stat-card"><div class="label">数据不足</div><div class="value warning">{{ low_data }}</div></div>
</div>

<div class="alert alert-info">
    <strong>说明：</strong> 预测基于历史消耗数据的加权移动平均（近期权重更高），仅作参考。
    样本量不足（有消耗记录的天数不足窗口30%）时会标记为"数据不足"，预测仅供参考。
</div>

<div class="table-wrap">
<table>
    <thead>
        <tr>
            <th>物品</th><th>当前库存</th><th>日均消耗</th><th>预计耗尽</th>
            <th>安全天数</th><th>建议补货</th><th>状态</th>
        </tr>
    </thead>
    <tbody>
        {% for s in suggestions %}
        <tr>
            <td><a href="{{ url_for('prediction.detail', item_id=s.item_id) }}">{{ s.name }}</a></td>
            <td>{{ s.current_stock }} {{ s.unit }}</td>
            <td>{{ s.daily_avg }} {{ s.unit }}/天</td>
            <td>
                {% if s.exhaustion %}
                    {{ s.exhaustion.date }}
                    <span class="text-sm text-muted">({{ s.exhaustion.days_left }}天)</span>
                {% else %}-{% endif %}
            </td>
            <td>{{ s.safety_days }}天</td>
            <td><strong>{{ s.suggested_qty }} {{ s.unit }}</strong></td>
            <td>
                {% if not s.reliable %}
                    <span class="badge badge-default">数据不足</span>
                {% elif s.need_replenish %}
                    <span class="badge badge-warning">建议补货</span>
                {% else %}
                    <span class="badge badge-success">库存充足</span>
                {% endif %}
                {% if s.anomaly %}<span class="badge badge-danger mt-1" style="display:block;">异常</span>{% endif %}
            </td>
        </tr>
        {% endfor %}
    </tbody>
</table>
</div>
"""))

write("prediction/detail.html", ext("""
<div class="page-header">
    <a href="{{ url_for('prediction.index') }}" class="text-sm">← 返回预测列表</a>
    <h2 style="margin-top:8px;">{{ item.name }} - 预测详情</h2>
</div>

<div class="stats-grid">
    <div class="stat-card"><div class="label">当前库存</div><div class="value accent">{{ current_stock }} {{ item.unit }}</div></div>
    {% if exhaustion %}
    <div class="stat-card">
        <div class="label">预计耗尽</div>
        <div class="value {% if exhaustion.days_left < 7 %}danger{% elif exhaustion.days_left < 14 %}warning{% endif %}">
            {{ exhaustion.days_left }} 天
        </div>
    </div>
    {% endif %}
</div>

<div class="card">
    <div class="card-title">不同预测窗口对比</div>
    <table>
        <thead><tr><th>窗口</th><th>日均消耗（加权）</th><th>有记录天数</th><th>可靠性</th></tr></thead>
        <tbody>
            {% for w, p in window_predictions.items() %}
            <tr>
                <td>{{ w }} 天</td>
                <td><strong>{{ p.daily_avg }} {{ item.unit }}/天</strong></td>
                <td>{{ p.data_days }} 天</td>
                <td>
                    {% if p.reliable %}<span class="badge badge-success">可靠</span>
                    {% else %}<span class="badge badge-warning">数据不足</span>{% endif %}
                    {% if p.msg %}<span class="text-sm text-muted ml-2">{{ p.msg }}</span>{% endif %}
                </td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
</div>

{% if anomaly %}
<div class="alert alert-warning">
    <strong>⚠️ 异常检测：</strong>{{ anomaly.message }}
</div>
{% endif %}

{% if suggestion %}
<div class="card">
    <div class="card-title">补货建议计算依据</div>
    <div class="detail-grid">
        <div class="detail-item"><div class="label">当前库存</div><div class="value">{{ suggestion.current_stock }} {{ item.unit }}</div></div>
        <div class="detail-item"><div class="label">加权日均消耗</div><div class="value">{{ suggestion.daily_avg }} {{ item.unit }}/天</div></div>
        <div class="detail-item"><div class="label">安全库存天数</div><div class="value">{{ suggestion.safety_days }} 天</div></div>
        <div class="detail-item"><div class="label">最低库存</div><div class="value">{{ suggestion.min_stock or '-' }}</div></div>
        <div class="detail-item"><div class="label">建议补货量</div><div class="value accent">{{ suggestion.suggested_qty }} {{ item.unit }}</div></div>
    </div>
    <div class="text-sm text-muted mt-3">
        补货建议 = max(0, 日均消耗 × (安全天数 + 7) - 当前库存)
    </div>
</div>
{% endif %}

<div class="card">
    <div class="card-title">90天消耗历史</div>
    <div class="chart-container" style="height:200px;">
        <canvas id="historyChart"></canvas>
    </div>
</div>

{% block scripts %}
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<script>
const hist = {{ history | tojson }};
new Chart(document.getElementById('historyChart'), {
    type: 'bar',
    data: {
        labels: hist.map(h => h.date),
        datasets: [{
            label: '日消耗量',
            data: hist.map(h => h.qty),
            backgroundColor: 'rgba(59,111,235,0.6)'
        }]
    },
    options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: { y: { beginAtZero: true } }
    }
});
</script>
{% endblock %}
"""))

# ============ 浪费分析 ============
write("waste/index.html", ext("""
<div class="page-header">
    <h2>闲置与浪费分析</h2>
    <p>近 <select onchange="location.href='?days='+this.value" style="border:none;background:transparent;font-weight:600;">
        <option value="30" {% if days==30 %}selected{% endif %}>30</option>
        <option value="90" {% if days==90 %}selected{% endif %}>90</option>
        <option value="180" {% if days==180 %}selected{% endif %}>180</option>
    </select> 天数据</p>
</div>

<div class="stats-grid">
    <div class="stat-card"><div class="label">浪费记录</div><div class="value">{{ waste_summary.count }}</div></div>
    <div class="stat-card"><div class="label">浪费成本</div><div class="value danger">¥{{ waste_summary.total_cost }}</div></div>
    <div class="stat-card"><div class="label">长期未使用(60天+)</div><div class="value warning">{{ idle_items|length }}</div></div>
</div>

<div style="display:grid; grid-template-columns: 1fr 1fr; gap:16px;">
    <!-- 浪费明细 -->
    <div class="card">
        <div class="card-title">浪费记录明细</div>
        {% if waste_summary.records %}
        <table>
            <thead><tr><th>日期</th><th>物品</th><th>数量</th><th>成本</th><th>原因</th></tr></thead>
            <tbody>
                {% for w in waste_summary.records[:20] %}
                <tr>
                    <td>{{ w.waste_date }}</td>
                    <td>{{ w.name }}</td>
                    <td>{{ w.quantity }} {{ w.unit }}</td>
                    <td class="danger">¥{{ w.estimated_cost }}</td>
                    <td><span class="badge badge-default">{{ w.reason }}</span></td>
                </tr>
                {% endfor %}
            </tbody>
        </table>
        {% endif %}
    </div>

    <!-- 按原因汇总 -->
    <div class="card">
        <div class="card-title">按原因汇总</div>
        {% if waste_summary.by_reason %}
        <table>
            <thead><tr><th>原因</th><th>次数</th><th>成本</th></tr></thead>
            <tbody>
                {% for reason, data in waste_summary.by_reason.items() %}
                <tr><td>{{ reason }}</td><td>{{ data.count }}</td><td>¥{{ data.cost|round(2) }}</td></tr>
                {% endfor %}
            </tbody>
        </table>
        {% endif %}
    </div>
</div>

<div class="card">
    <div class="card-title">长期未使用物品（闲置60天以上）</div>
    {% if idle_items %}
    <table>
        <thead><tr><th>物品</th><th>分类</th><th>当前库存</th><th>状态</th></tr></thead>
        <tbody>
            {% for item in idle_items %}
            <tr>
                <td><a href="{{ url_for('items.item_detail', item_id=item.item_id) }}">{{ item.name }}</a></td>
                <td>{{ item.category }}</td>
                <td>{{ item.current_stock }} {{ item.unit }}</td>
                <td><span class="badge badge-warning">闲置</span></td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
    {% else %}
    <div class="empty-state"><div class="icon">✅</div><div class="title">所有物品近期都有使用</div></div>
    {% endif %}
</div>
"""))

print("分析/预测/浪费模板完成")
