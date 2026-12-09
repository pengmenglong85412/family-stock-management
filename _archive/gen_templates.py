"""批量生成模板的辅助脚本"""
import os

BASE = r"C:\Users\PENG\Documents\Trae-CN\temp_20261209_01\templates"

def write(path, content):
    full = os.path.join(BASE, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"  ✓ {path}")

def ext(content):
    return "{% extends 'base.html' %}\n" + content

# ============ 物品管理 ============
write("items/list.html", ext("""
{% block title %}物品管理{% endblock %}
{% block content %}
<div class="page-header">
    <h2>物品管理</h2>
    <p>管理家庭物资的基础信息</p>
</div>

<div class="toolbar">
    <a href="{{ url_for('items.add_item') }}" class="btn btn-primary">+ 新增物品</a>
    <form method="get" style="display:flex; gap:8px;">
        <input type="text" name="search" value="{{ search }}" placeholder="搜索物品..." class="form-control" style="width:200px;">
        <select name="category" class="form-control" style="width:120px;">
            <option value="">全部分类</option>
            {% for c in categories %}<option value="{{ c }}" {% if c == selected_category %}selected{% endif %}>{{ c }}</option>{% endfor %}
        </select>
        <select name="status" class="form-control" style="width:120px;">
            <option value="">全部状态</option>
            <option value="active" {% if status == 'active' %}selected{% endif %}>启用中</option>
            <option value="inactive" {% if status == 'inactive' %}selected{% endif %}>已停用</option>
        </select>
        <button type="submit" class="btn btn-secondary">筛选</button>
    </form>
</div>

<div class="table-wrap">
<table>
    <thead>
        <tr>
            <th>ID</th><th>名称</th><th>分类</th><th>单位</th><th>当前库存</th>
            <th>最低库存</th><th>安全天数</th><th>状态</th><th>操作</th>
        </tr>
    </thead>
    <tbody>
        {% for item in items %}
        <tr>
            <td class="text-muted">{{ item.item_id }}</td>
            <td><a href="{{ url_for('items.item_detail', item_id=item.item_id) }}">{{ item.name }}</a>
                {% if item.alias %}<br><span class="text-sm text-muted">别名: {{ item.alias }}</span>{% endif %}</td>
            <td><span class="badge badge-info">{{ item.category }}</span></td>
            <td>{{ item.unit }}</td>
            <td>
                <strong>{{ item.current_stock }}</strong>
                {% if item.current_stock <= 0 %}<span class="status-empty">缺货</span>
                {% elif item.min_stock and item.current_stock <= item.min_stock %}<span class="status-low">低</span>{% endif %}
            </td>
            <td>{{ item.min_stock or '-' }}</td>
            <td>{{ item.safety_days }}天</td>
            <td>
                {% if item.is_active %}<span class="badge badge-success">启用</span>
                {% else %}<span class="badge badge-default">停用</span>{% endif %}
            </td>
            <td>
                <a href="{{ url_for('items.edit_item', item_id=item.item_id) }}" class="btn btn-sm btn-secondary">编辑</a>
                <button class="btn btn-sm btn-danger" onclick="deleteItem('{{ item.item_id }}', '{{ item.name }}')">删除</button>
            </td>
        </tr>
        {% endfor %}
    </tbody>
</table>
</div>

<script>
function deleteItem(id, name) {
    if(confirm('确定删除/停用 "' + name + '" 吗？有历史流水的物品将自动停用而非删除。')) {
        fetch('/items/' + id + '/delete', {method:'POST'})
            .then(r=>r.json()).then(d=>{alert(d.message); location.reload();});
    }
}
</script>
{% endblock %}
"""))

write("items/form.html", ext("""
{% block title %}{% if item %}编辑物品{% else %}新增物品{% endif %}{% endblock %}
{% block content %}
<div class="page-header">
    <h2>{% if item %}编辑物品{% else %}新增物品{% endif %}</h2>
</div>

{% if error %}<div class="alert alert-danger">{{ error }}</div>{% endif %}

<form method="post" class="card">
    <div class="form-grid">
        <div class="form-group">
            <label>物品名称 *</label>
            <input type="text" name="name" class="form-control" value="{{ item.name if item else '' }}" required>
        </div>
        <div class="form-group">
            <label>分类 *</label>
            <select name="category" class="form-control" required>
                {% for c in categories %}
                    <option value="{{ c }}" {% if item and item.category == c %}selected{% endif %}>{{ c }}</option>
                {% endfor %}
            </select>
        </div>
        <div class="form-group">
            <label>计量单位 *</label>
            <input type="text" name="unit" class="form-control" value="{{ item.unit if item else '个' }}" required>
        </div>
        <div class="form-group">
            <label>规格</label>
            <input type="text" name="specification" class="form-control" value="{{ item.specification if item else '' }}">
        </div>
        <div class="form-group">
            <label>参考单价</label>
            <input type="number" step="0.01" name="reference_unit_price" class="form-control" value="{{ item.reference_unit_price if item else 0 }}">
        </div>
        <div class="form-group">
            <label>默认购买量</label>
            <input type="number" step="0.01" name="default_purchase_quantity" class="form-control" value="{{ item.default_purchase_quantity if item else 0 }}">
        </div>
        <div class="form-group">
            <label>最低库存</label>
            <input type="number" step="0.01" name="min_stock" class="form-control" value="{{ item.min_stock if item else 0 }}">
        </div>
        <div class="form-group">
            <label>安全库存天数</label>
            <input type="number" name="safety_days" class="form-control" value="{{ item.safety_days if item else 7 }}">
        </div>
        <div class="form-group">
            <label>名称别名</label>
            <input type="text" name="alias" class="form-control" value="{{ item.alias if item else '' }}" placeholder="如：西红柿/番茄">
        </div>
        <div class="form-group" style="grid-column: span 2;">
            <label>储存提示</label>
            <textarea name="storage_note" class="form-control">{{ item.storage_note if item else '' }}</textarea>
        </div>
    </div>
    <div style="margin-top:20px; display:flex; gap:10px;">
        <button type="submit" class="btn btn-primary">保存</button>
        <a href="{{ url_for('items.list_items') }}" class="btn btn-secondary">取消</a>
    </div>
</form>
{% endblock %}
"""))

write("items/detail.html", ext("""
{% block title %}{{ item.name }} - 详情{% endblock %}
{% block content %}
<div class="page-header">
    <a href="{{ url_for('items.list_items') }}" class="text-sm">← 返回列表</a>
    <h2 style="margin-top:8px;">{{ item.name }}</h2>
</div>

<div class="card">
    <div class="detail-grid">
        <div class="detail-item"><div class="label">当前库存</div><div class="value">{{ current_stock }} {{ item.unit }}</div></div>
        <div class="detail-item"><div class="label">分类</div><div class="value">{{ item.category }}</div></div>
        <div class="detail-item"><div class="label">最低库存</div><div class="value">{{ item.min_stock or '-' }}</div></div>
        <div class="detail-item"><div class="label">安全库存天数</div><div class="value">{{ item.safety_days }} 天</div></div>
        <div class="detail-item"><div class="label">参考单价</div><div class="value">¥{{ item.reference_unit_price or '-' }}</div></div>
        <div class="detail-item"><div class="label">储存提示</div><div class="value" style="font-weight:normal;">{{ item.storage_note or '-' }}</div></div>
    </div>
</div>

<div style="display:grid; grid-template-columns: 1fr 1fr; gap:16px;">
    <!-- 预测 -->
    <div class="card">
        <div class="card-title">消耗预测与补货建议</div>
        {% if prediction %}
        <div class="detail-grid">
            <div class="detail-item">
                <div class="label">日均消耗（加权）</div>
                <div class="value">{{ prediction.daily_avg }} {{ item.unit }}</div>
            </div>
            <div class="detail-item">
                <div class="label">数据天数</div>
                <div class="value">{{ prediction.data_days }} 天</div>
            </div>
        </div>
        {% if exhaustion %}
        <div class="mt-2">
            预计耗尽：<strong>{{ exhaustion.date }}</strong>（还可用 {{ exhaustion.days_left }} 天）
            {% if not exhaustion.reliable %}<span class="text-sm text-muted"> · ⚠ {{ exhaustion.msg }}</span>{% endif %}
        </div>
        {% endif %}
        {% if replenish %}
        <div class="mt-2">
            建议补货：<strong>{{ replenish.suggested_qty }} {{ item.unit }}</strong>
            （覆盖 {{ replenish.safety_days }} 天安全库存）
        </div>
        {% endif %}
        {% else %}
        <div class="empty-state"><div class="icon">🔮</div><div class="title">暂无足够消耗数据生成预测</div></div>
        {% endif %}
    </div>

    <!-- 保质期 -->
    <div class="card">
        <div class="card-title">保质期信息</div>
        {% if item.expiry_date %}
            到期日期：{{ item.expiry_date }}
        {% elif item.production_date %}
            生产日期：{{ item.production_date }}（未填写保质期）
        {% else %}
            <span class="text-muted">未填写保质期信息</span>
        {% endif %}
        <div class="text-sm text-muted mt-2" style="font-size:11px;">※ 保质期仅作信息展示，不会自动提醒或扣减库存</div>
    </div>
</div>

<!-- 购买历史 -->
<div class="card mt-3">
    <div class="card-title">近期购买</div>
    {% if purchases %}
    <table>
        <thead><tr><th>日期</th><th>数量</th><th>单价</th><th>总额</th><th>保质期</th></tr></thead>
        <tbody>
            {% for p in purchases %}
            <tr>
                <td>{{ p.purchase_date }}</td>
                <td>{{ p.quantity }} {{ p.unit }}</td>
                <td>¥{{ p.unit_price }}</td>
                <td>¥{{ p.total_cost }}</td>
                <td>{{ p.expiry_date or '未填写' }}</td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
    {% else %}
    <div class="empty-state"><div class="icon">🛒</div><div class="title">暂无购买记录</div></div>
    {% endif %}
</div>

<!-- 消耗历史 -->
<div class="card">
    <div class="card-title">近期消耗</div>
    {% if usages %}
    <table>
        <thead><tr><th>时间</th><th>数量</th><th>类型</th><th>备注</th></tr></thead>
        <tbody>
            {% for u in usages %}
            <tr>
                <td>{{ u.used_at }}</td>
                <td>{{ u.quantity }} {{ u.unit }}</td>
                <td><span class="badge badge-default">{{ u.usage_type }}</span></td>
                <td class="text-sm">{{ u.note or '-' }}</td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
    {% else %}
    <div class="empty-state"><div class="icon">📋</div><div class="title">暂无消耗记录</div></div>
    {% endif %}
</div>
{% endblock %}
"""))

# ============ 库存管理 ============
write("inventory/list.html", ext("""
{% block title %}库存管理{% endblock %}
{% block content %}
<div class="page-header">
    <h2>库存管理</h2>
    <p>查看所有物品的当前库存状态</p>
</div>

<div class="toolbar">
    <a href="{{ url_for('inventory.opening_inventory') }}" class="btn btn-secondary">📥 期初库存录入</a>
    <a href="{{ url_for('inventory.adjust_stock') }}" class="btn btn-secondary">⚖️ 盘点调整</a>
    <select onchange="location.href='?status='+this.value+'&category={{ filter_cat }}'" class="form-control" style="width:140px;">
        <option value="" {% if not filter_status %}selected{% endif %}>全部状态</option>
        <option value="正常" {% if filter_status=='正常' %}selected{% endif %}>正常</option>
        <option value="低库存" {% if filter_status=='低库存' %}selected{% endif %}>低库存</option>
        <option value="缺货" {% if filter_status=='缺货' %}selected{% endif %}>缺货</option>
    </select>
    <select onchange="location.href='?status={{ filter_status }}&category='+this.value" class="form-control" style="width:140px;">
        <option value="">全部分类</option>
        {% for c in categories %}<option value="{{ c }}" {% if filter_cat==c %}selected{% endif %}>{{ c }}</option>{% endfor %}
    </select>
</div>

<div class="table-wrap">
<table>
    <thead>
        <tr><th>物品</th><th>分类</th><th>当前库存</th><th>最低库存</th><th>状态</th><th>保质期</th><th>操作</th></tr>
    </thead>
    <tbody>
        {% for s in stocks %}
        <tr>
            <td><a href="{{ url_for('items.item_detail', item_id=s.item_id) }}">{{ s.name }}</a></td>
            <td>{{ s.category }}</td>
            <td><strong>{{ s.current_stock }} {{ s.unit }}</strong></td>
            <td>{{ s.min_stock or '-' }}</td>
            <td>
                {% if s.stock_status == '缺货' %}<span class="badge badge-danger">缺货</span>
                {% elif s.stock_status == '低库存' %}<span class="badge badge-warning">低库存</span>
                {% else %}<span class="badge badge-success">正常</span>{% endif %}
            </td>
            <td>
                {% if s.expiry_date %}
                    {{ s.expiry_date }}
                {% else %}
                    <span class="text-muted">未填写</span>
                {% endif %}
            </td>
            <td>
                <a href="{{ url_for('inventory.stock_history', item_id=s.item_id) }}" class="btn btn-sm btn-secondary">历史</a>
            </td>
        </tr>
        {% endfor %}
    </tbody>
</table>
</div>
{% endblock %}
"""))

write("inventory/adjust.html", ext("""
{% block title %}库存盘点调整{% endblock %}
{% block content %}
<div class="page-header">
    <h2>库存盘点调整</h2>
    <p>记录盘点后的库存变化（调整前后都会保留记录）</p>
</div>

<form method="post" class="card" id="adjustForm">
    <div class="form-grid">
        <div class="form-group">
            <label>选择物品 *</label>
            <select name="item_id" id="itemSelect" class="form-control" required onchange="updateCurrentStock()">
                <option value="">请选择...</option>
                {% for item in items %}
                <option value="{{ item.item_id }}">{{ item.name }} ({{ item.unit }})</option>
                {% endfor %}
            </select>
        </div>
        <div class="form-group">
            <label>当前系统库存</label>
            <input type="text" id="currentStock" class="form-control" disabled placeholder="选择物品后显示">
        </div>
        <div class="form-group">
            <label>盘点后实际库存 *</label>
            <input type="number" step="0.01" name="new_quantity" class="form-control" required>
        </div>
        <div class="form-group" style="grid-column: span 2;">
            <label>调整原因 *</label>
            <input type="text" name="reason" class="form-control" required placeholder="如：过期报废、盘点损耗、发现遗漏等">
        </div>
    </div>
    <div style="margin-top:20px;">
        <button type="submit" class="btn btn-primary">保存调整</button>
    </div>
</form>

<script>
const stocks = {{ stocks|default([])|tojson }};
function updateCurrentStock() {
    const sel = document.getElementById('itemSelect').value;
    document.getElementById('currentStock').value = sel ? '请稍候计算...' : '';
}
// 简化版：直接提交后后端计算
document.getElementById('adjustForm').addEventListener('submit', function(e) {
    e.preventDefault();
    const fd = new FormData(this);
    fetch('', {method:'POST', body:fd}).then(r=>r.json()).then(d=>{
        alert(d.message);
    });
});
</script>
{% endblock %}
"""))

write("inventory/opening.html", ext("""
{% block title %}期初库存录入{% endblock %}
{% block content %}
<div class="page-header">
    <h2>期初库存录入</h2>
    <p>首次使用系统时，录入家庭已有的物资库存（独立于购买支出）</p>
</div>

<div style="display:grid; grid-template-columns: 1fr 1fr; gap:16px;">
    <!-- 录入表单 -->
    <form method="post" class="card" id="openingForm">
        <div class="card-title">录入期初库存</div>
        <div class="form-grid">
            <div class="form-group">
                <label>物品 *</label>
                <select name="item_id" class="form-control" required>
                    <option value="">请选择...</option>
                    {% for item in items %}
                    <option value="{{ item.item_id }}">{{ item.name }} ({{ item.unit }})</option>
                    {% endfor %}
                </select>
            </div>
            <div class="form-group">
                <label>数量 *</label>
                <input type="number" step="0.01" name="quantity" class="form-control" required>
            </div>
            <div class="form-group">
                <label>录入日期</label>
                <input type="date" name="opening_date" class="form-control" value="{{ now().strftime('%Y-%m-%d') if now else '' }}">
            </div>
            <div class="form-group">
                <label>来源说明</label>
                <input type="text" name="source" class="form-control" value="家庭现有物资盘点录入">
            </div>
            <div class="form-group" style="grid-column: span 2;">
                <label>备注</label>
                <textarea name="note" class="form-control"></textarea>
            </div>
        </div>
        <div style="margin-top:16px;">
            <button type="submit" class="btn btn-primary">保存</button>
        </div>
    </form>

    <!-- 已有期初库存 -->
    <div class="card">
        <div class="card-title">已有期初库存记录 ({{ openings|length }})</div>
        {% if openings %}
        <table>
            <thead><tr><th>物品</th><th>数量</th><th>日期</th></tr></thead>
            <tbody>
                {% for o in openings[:20] %}
                <tr>
                    <td>{{ o.item_name }}</td>
                    <td>{{ o.quantity }} {{ o.unit }}</td>
                    <td>{{ o.opening_date }}</td>
                </tr>
                {% endfor %}
            </tbody>
        </table>
        {% else %}
        <div class="empty-state"><div class="icon">📥</div><div class="title">还没有录入期初库存</div></div>
        {% endif %}
    </div>
</div>

<script>
document.getElementById('openingForm').addEventListener('submit', function(e) {
    e.preventDefault();
    const fd = new FormData(this);
    fetch('', {method:'POST', body:fd}).then(r=>r.json()).then(d=>{
        alert(d.message); location.reload();
    });
});
</script>
{% endblock %}
"""))

write("inventory/history.html", ext("""
{% block title %}{{ item.name }} - 库存历史{% endblock %}
{% block content %}
<div class="page-header">
    <a href="{{ url_for('inventory.stock_list') }}" class="text-sm">← 返回库存列表</a>
    <h2 style="margin-top:8px;">{{ item.name }} - 库存变动历史</h2>
</div>

<div class="stats-grid">
    <div class="stat-card">
        <div class="label">当前库存</div>
        <div class="value accent">{{ current_stock }} {{ item.unit }}</div>
    </div>
</div>

<div class="card">
    <div class="card-title">90天库存变化</div>
    {% if history %}
    <table>
        <thead><tr><th>日期</th><th>库存</th></tr></thead>
        <tbody>
            {% for date, qty in history.items() %}
            <tr>
                <td>{{ date }}</td>
                <td>{{ qty }} {{ item.unit }}</td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
    {% else %}
    <div class="empty-state"><div class="icon">📊</div><div class="title">暂无历史数据</div></div>
    {% endif %}
</div>

<div class="card">
    <div class="card-title">全部变动流水</div>
    {% if flows %}
    <table>
        <thead><tr><th>时间</th><th>类型</th><th>数量变化</th></tr></thead>
        <tbody>
            {% for f in flows %}
            <tr>
                <td>{{ f.date }}</td>
                <td>
                    {% if f.type == '期初入库' %}<span class="badge badge-info">期初入库</span>
                    {% elif f.type == '购买入库' %}<span class="badge badge-success">购买入库</span>
                    {% elif f.type == '日常消耗' %}<span class="badge badge-warning">日常消耗</span>
                    {% elif f.type == '食品报损' %}<span class="badge badge-danger">食品报损</span>
                    {% elif f.type == '退货出库' %}<span class="badge badge-default">退货出库</span>
                    {% else %}{{ f.type }}{% endif %}
                </td>
                <td style="color:{% if f.qty > 0 %}#22a06b{% else %}#d8475c{% endif %};">
                    {{ "+" if f.qty > 0 else "" }}{{ f.qty }} {{ item.unit }}
                </td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
    {% else %}
    <div class="empty-state"><div class="icon">📋</div><div class="title">暂无流水记录</div></div>
    {% endif %}
</div>
{% endblock %}
"""))

print("物品/库存模板生成完成")
