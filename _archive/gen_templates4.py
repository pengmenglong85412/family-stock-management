"""生成剩余模板 - 菜谱/菜单/导入/设置/错误"""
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

# ============ 菜谱 ============
write("recipes/list.html", ext("""
<div class="page-header"><h2>菜谱中心</h2><p>共 {{ recipes|length }} 道菜谱</p></div>

<div class="toolbar">
    <input type="text" value="{{ keyword }}" placeholder="搜索菜名/食材..." class="form-control" style="width:220px;"
           onkeydown="if(event.key=='Enter')doSearch()">
    <select onchange="doSearch()" class="form-control" style="width:140px;">
        <option value="">全部菜系</option>
        {% for c in cuisines %}<option value="{{ c }}" {% if selected_cuisine==c %}selected{% endif %}>{{ c }}</option>{% endfor %}
    </select>
    <select onchange="doSearch()" class="form-control" style="width:140px;">
        <option value="">全部类型</option>
        {% for t in dish_types %}<option value="{{ t }}" {% if selected_type==t %}selected{% endif %}>{{ t }}</option>{% endfor %}
    </select>
    <a href="{{ url_for('recipes.match_by_stock') }}" class="btn btn-primary">🧺 按库存匹配</a>
    <script>function doSearch(){
        const k = document.querySelectorAll('input[placeholder="搜索菜名/食材..."]')[0].value;
        const c = document.querySelectorAll('select')[0].value;
        const t = document.querySelectorAll('select')[1].value;
        location.href='?keyword='+encodeURIComponent(k)+'&cuisine='+encodeURIComponent(c)+'&dish_type='+encodeURIComponent(t);
    }</script>
</div>

<div style="display:grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap:14px;">
    {% for r in recipes %}
    <div class="card" style="margin:0; padding:16px;">
        <h3 style="font-size:15px; font-weight:600; margin-bottom:6px;">
            <a href="{{ url_for('recipes.recipe_detail', recipe_id=r.recipe_id) }}">{{ r.name }}</a>
        </h3>
        <div class="text-sm" style="color:var(--text-secondary); margin-bottom:8px;">
            <span class="badge badge-info">{{ r.cuisine or '家常菜' }}</span>
            {% if r.dish_type %}<span class="badge badge-default">{{ r.dish_type }}</span>{% endif %}
            {% if r.flavor %}<span class="badge badge-default">{{ r.flavor }}</span>{% endif %}
        </div>
        <div class="text-sm text-muted" style="overflow:hidden; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical;">
            食材：{{ r.ingredients_text }}
        </div>
        <div class="mt-2 flex gap-2 align-center text-sm">
            {% if r.cook_time %}<span class="text-muted">⏱ {{ r.cook_time }}</span>{% endif %}
            {% if r.servings %}<span class="text-muted">👥 {{ r.servings }}人份</span>{% endif %}
            {% if r.has_quantity_info %}<span class="badge badge-success ml-auto">有用量</span>
            {% else %}<span class="badge badge-default ml-auto">无用量</span>{% endif %}
        </div>
    </div>
    {% endfor %}
</div>
"""))

write("recipes/match.html", ext("""
<div class="page-header">
    <h2>按库存匹配菜谱</h2>
    <p>根据当前库存，自动匹配可做的菜谱</p>
</div>

<div class="tabs">
    <a href="?tab=all" class="tab {% if tab=='all' or not tab %}active{% endif %}">全部 ({{ recipes|length }})</a>
    <a href="?tab=can_make" class="tab {% if tab=='can_make' %}active{% endif %}">✓ 可立即制作 ({{ recipes|selectattr('can_make')|list|length }})</a>
    <a href="?tab=missing_few" class="tab {% if tab=='missing_few' %}active{% endif %}">△ 缺少量食材 ({{ recipes|selectattr('missing')|selectattr('missing','le',2)|list|length }})</a>
    <a href="?tab=missing_many" class="tab {% if tab=='missing_many' %}active{% endif %}">✗ 缺较多食材</a>
</div>

<div style="display:grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap:14px;">
    {% for r in recipes %}
    <div class="card" style="margin:0; padding:16px;">
        <div class="flex justify-between align-center">
            <h3 style="font-size:15px; font-weight:600;">
                <a href="{{ url_for('recipes.recipe_detail', recipe_id=r.recipe_id) }}">{{ r.name }}</a>
            </h3>
            <div>
                {% if r.can_make %}<span class="badge badge-success">可做</span>
                {% elif r.missing <= 2 %}<span class="badge badge-warning">缺{{ r.missing }}种</span>
                {% else %}<span class="badge badge-danger">缺{{ r.missing }}种</span>{% endif %}
            </div>
        </div>
        <div class="mt-2">
            <div style="display:flex; gap:4px; flex-wrap:wrap;">
                <span class="badge badge-success">{{ r.matched }} 可做</span>
                {% if r.missing > 0 %}
                <span class="badge badge-danger">{{ r.missing }} 缺少</span>
                {% endif %}
            </div>
            {% if r.missing_ings %}
            <div class="text-sm text-muted mt-1">缺少：{{ r.missing_ings|join('、') }}</div>
            {% endif %}
        </div>
        <div class="mt-2 progress" style="height:4px;">
            <div class="progress-bar {% if r.match_score >= 0.8 %}success{% elif r.match_score >= 0.5 %}warning{% else %}danger{% endif %}"
                 style="width:{{ (r.match_score * 100)|int }}%;"></div>
        </div>
    </div>
    {% endfor %}
</div>
{% if not recipes %}
<div class="empty-state"><div class="icon">🍳</div><div class="title">无匹配结果</div></div>
{% endif %}
"""))

write("recipes/detail.html", ext("""
<div class="page-header">
    <a href="{{ url_for('recipes.list_recipes') }}" class="text-sm">← 返回菜谱列表</a>
    <h2 style="margin-top:8px;">{{ recipe.name }}</h2>
    <p class="text-muted">{{ recipe.cuisine or '家常菜' }} {% if recipe.dish_type %}· {{ recipe.dish_type }}{% endif %}{% if recipe.flavor %}· {{ recipe.flavor }}{% endif %}</p>
</div>

<div class="card">
    <div class="detail-grid">
        <div class="detail-item"><div class="label">菜系</div><div class="value">{{ recipe.cuisine or '-' }}</div></div>
        <div class="detail-item"><div class="label">菜品类型</div><div class="value">{{ recipe.dish_type or '-' }}</div></div>
        <div class="detail-item"><div class="label">烹饪方式</div><div class="value">{{ recipe.cook_method or '-' }}</div></div>
        <div class="detail-item"><div class="label">烹饪时间</div><div class="value">{{ recipe.cook_time or '-' }}</div></div>
        <div class="detail-item"><div class="label">口味</div><div class="value">{{ recipe.flavor or '-' }}</div></div>
        <div class="detail-item"><div class="label">适合人数</div><div class="value">{{ recipe.servings }} 人份</div></div>
    </div>
</div>

<!-- 食材清单 -->
<div class="card">
    <div class="card-title">食材清单</div>
    {% if ingredients %}
    <table>
        <thead><tr><th>食材</th><th>用量</th><th>库存状态</th></tr></thead>
        <tbody>
            {% for ing in ingredients %}
            <tr>
                <td>
                    {{ ing.ingredient_name }}
                    {% if ing.is_optional %}<span class="text-sm text-muted">（可选）</span>{% endif %}
                </td>
                <td>
                    {% if ing.quantity %}
                        {{ ing.quantity }} {{ ing.unit or '' }}
                    {% else %}
                        <span class="text-muted">需确认用量</span>
                    {% endif %}
                </td>
                <td>
                    {% if ing.in_stock %}
                        <span class="badge badge-success">✓ 有库存</span>
                    {% elif ing.item_id %}
                        <span class="badge badge-warning">需购买</span>
                    {% else %}
                        <span class="badge badge-default">未关联</span>
                    {% endif %}
                </td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
    {% endif %}
</div>

{% if recipe.steps %}
<div class="card">
    <div class="card-title">制作步骤</div>
    <div style="white-space:pre-line; line-height:1.8;">{{ recipe.steps }}</div>
</div>
{% endif %}

<div class="card">
    <div class="card-title">菜谱信息</div>
    <div class="text-sm text-muted">
        <p>来源：{{ recipe.data_source or '课程演示示例菜谱' }}</p>
        <p>数据质量：{{ recipe.data_quality or '示例数据' }}</p>
        {% if recipe.has_quantity_info %}
        <p class="text-success">✓ 本菜谱含食材用量，可用于库存匹配和精确扣减</p>
        {% else %}
        <p class="text-warning">⚠ 本菜谱未提供精确食材用量，仅用于展示和推荐，不能直接扣减库存</p>
        {% endif %}
    </div>
</div>
"""))

# ============ 菜单计划 ============
write("mealplan/list.html", ext("""
<div class="page-header">
    <h2>菜单计划</h2>
    <p>{{ start_date }} ~ {{ to_date }}（{{ days }}天）</p>
</div>

<div class="toolbar">
    <a href="{{ url_for('mealplan.generate_plan') }}" class="btn btn-primary">✨ 自动生成菜单</a>
    <a href="{{ url_for('mealplan.list_plans') }}" class="btn btn-secondary">重置</a>
</div>

{% if by_date %}
{% for date, plans in by_date.items() %}
<div class="card">
    <div class="card-title">
        {{ date }}
        {% set d = date %}
        {% if d == start_date %}（今天）{% endif %}
    </div>
    <div style="display:grid; grid-template-columns: repeat(3, 1fr); gap:12px;">
        {% for mt in ['早餐', '午餐', '晚餐'] %}
        {% set found = [] %}
        {% for p in plans if p.meal_type == mt %}{% set _ = found.append(p) %}{% endfor %}
        <div style="background:#fafbfc; padding:12px; border-radius:6px;">
            <div class="text-sm text-muted" style="margin-bottom:4px;">{{ mt }}</div>
            {% if found %}
            {% for p in found %}
            <div>
                <a href="{{ url_for('recipes.recipe_detail', recipe_id=p.recipe_id) }}">{{ p.recipe_name }}</a>
                <span class="text-sm text-muted">({{ p.people_count }}人份)</span>
            </div>
            {% endfor %}
            {% else %}
            <div class="text-muted text-sm">未安排</div>
            {% endif %}
        </div>
        {% endfor %}
    </div>
</div>
{% endfor %}
{% else %}
<div class="empty-state">
    <div class="icon">📅</div>
    <div class="title">暂无菜单计划</div>
    <div class="desc">点击"自动生成菜单"根据库存推荐菜谱</div>
</div>
{% endif %}
"""))

write("mealplan/generate.html", ext("""
<div class="page-header">
    <h2>自动生成菜单计划</h2>
    <p>根据现有库存、日期和餐次自动推荐菜谱</p>
</div>

<form method="post" class="card">
    <div class="form-grid">
        <div class="form-group">
            <label>开始日期</label>
            <input type="date" name="start_date" class="form-control" value="{{ '2026-12-09' }}">
        </div>
        <div class="form-group">
            <label>计划天数</label>
            <select name="days" class="form-control">
                <option value="3">3天</option>
                <option value="7" selected>7天</option>
            </select>
        </div>
        <div class="form-group">
            <label>用餐人数</label>
            <input type="number" name="people_count" class="form-control" value="2" min="1" max="10">
        </div>
        <div class="form-group">
            <label>同一道菜最多重复次数</label>
            <input type="number" name="max_repeat" class="form-control" value="1" min="0" max="5">
        </div>
        <div class="form-group" style="grid-column: span 2;">
            <label>排除的食材（逗号分隔）</label>
            <input type="text" name="exclude_ings" class="form-control" placeholder="如：香菜, 苦瓜">
        </div>
    </div>
    <div style="margin-top:16px;">
        <button type="submit" class="btn btn-primary">✨ 生成菜单计划</button>
    </div>
</form>
"""))

write("mealplan/plan_result.html", ext("""
<div class="page-header">
    <h2>菜单计划生成完成</h2>
    <p>{{ start_date }} 起 {{ days }} 天 · {{ people }} 人份</p>
</div>

<div class="alert alert-success">✓ 菜单计划已保存到数据库</div>

<div class="card">
    <div class="card-title">生成的菜单</div>
    {% set current_date = '' %}
    {% for p in plan_items %}
    {% if p.plan_date != current_date %}
        {% if current_date != '' %}</div></div>{% endif %}
        <div class="card" style="margin-bottom:12px;">
        <div class="text-sm text-muted mb-2">{{ p.plan_date }}</div>
        <div style="display:grid; grid-template-columns: repeat(3, 1fr); gap:12px;">
        {% set _ = current_date.__class__ %}
        {% set current_date = p.plan_date %}
    {% endif %}
            <div style="background:#fafbfc; padding:10px; border-radius:6px;">
                <div class="text-sm text-muted" style="margin-bottom:4px;">{{ p.meal_type }}</div>
                <div>🍽 {{ p.recipe_name }}</div>
                <div class="text-sm text-muted">匹配度 {{ (p.match_score * 100)|int }}%</div>
            </div>
    {% endfor %}
    {% if plan_items %}</div></div>{% endif %}
</div>

<a href="{{ url_for('mealplan.list_plans') }}" class="btn btn-primary">查看完整计划</a>
"""))

# ============ 导入中心 ============
write("import_center/index.html", ext("""
<div class="page-header"><h2>数据导入中心</h2><p>一键加载演示数据，或从文件导入物品/购买/消耗/浪费记录</p></div>

<!-- 演示数据 -->
<div class="card">
    <div class="card-title">演示数据包</div>
    {% if demo_status and demo_status.loaded %}
        <div class="alert alert-info">
            ✓ 演示数据已加载：{{ demo_status.total }} 条记录
            <div class="text-sm mt-1">
                物品 {{ demo_status.counts.items }} · 期初 {{ demo_status.counts.opening_inventories }} · 
                购买 {{ demo_status.counts.purchase_batches }} · 消耗 {{ demo_status.counts.usage_records }} ·
                菜谱 {{ demo_status.counts.recipes }}
            </div>
        </div>
        <form method="post" action="/import/demo/load">
            <input type="hidden" name="action" value="reset">
            <button type="submit" class="btn btn-danger" onclick="return confirm('确定重置演示数据吗？（不影响真实数据）')">
                🗑 重置演示数据
            </button>
        </form>
    {% else %}
        <div class="empty-state">
            <div class="icon">📦</div>
            <div class="title">演示数据未加载</div>
            <div class="desc">点击下方按钮一键加载演示数据</div>
        </div>
        <form method="post" action="/import/demo/load">
            <input type="hidden" name="action" value="load">
            <button type="submit" class="btn btn-primary">📥 一键加载演示数据</button>
        </form>
    {% endif %}
    <div class="text-sm text-muted mt-3">
        ※ 演示数据与真实用户数据隔离（<code>is_demo_data = 1</code> 标记），重置不会影响您录入的真实数据。
        加载是幂等的，重复点击不会重复插入。
    </div>
</div>

<!-- 文件导入 -->
<div class="card">
    <div class="card-title">文件导入</div>
    <p class="text-sm text-muted mb-3">支持 CSV / XLSX 格式（本系统未安装 XLrd，不支持 XLS 格式）</p>
    <a href="{{ url_for('import_center.file_import') }}" class="btn btn-secondary">选择文件导入</a>
</div>

<!-- 数据质量 -->
<div class="card">
    <div class="card-title">数据质量检查</div>
    <a href="{{ url_for('import_center.data_quality') }}" class="btn btn-secondary">🔍 运行数据质量分析</a>
</div>
"""))

write("import_center/file.html", ext("""
<div class="page-header"><h2>文件导入</h2><p>从 CSV / XLSX 文件导入数据</p></div>

<div class="card">
    <div class="card-title">选择文件</div>
    <form method="post" enctype="multipart/form-data" id="importForm">
        <div class="form-group" style="max-width:400px;">
            <label>数据类型</label>
            <select name="import_type" class="form-control" required>
                <option value="items">物品基础信息</option>
                <option value="purchases">购买批次</option>
                <option value="usage">消耗记录</option>
                <option value="waste">浪费/报损记录</option>
            </select>
        </div>
        <div class="form-group" style="max-width:400px;">
            <label>选择文件 *</label>
            <input type="file" name="file" accept=".csv,.xlsx" class="form-control" required>
        </div>
        <div style="margin-top:16px;"><button type="submit" class="btn btn-primary">开始导入</button></div>
    </form>
    <div id="result" class="mt-3"></div>
</div>

<div class="card">
    <div class="card-title">导入字段说明</div>
    <div class="text-sm">
        <p><strong>物品：</strong>item_id, name, category, unit, storage_note</p>
        <p><strong>购买：</strong>purchase_id, item_id, item_name, purchase_date, quantity, unit, unit_price, total_cost, batch_note</p>
        <p><strong>消耗：</strong>usage_id, item_id, item_name, used_at, quantity, unit, usage_type, note</p>
        <p><strong>浪费：</strong>waste_id, item_id, item_name, waste_date, quantity, unit, estimated_cost, reason, note</p>
        <p class="text-muted mt-2">※ 导入使用事务，出错整体回滚；通过 ID 去重，重复导入不会重复增加库存。</p>
    </div>
</div>

<script>
document.getElementById('importForm').addEventListener('submit', function(e){
    e.preventDefault();
    const fd = new FormData(this);
    fetch('', {method:'POST', body:fd}).then(r=>r.json()).then(d=>{
        const div = document.getElementById('result');
        if(d.success){
            div.innerHTML = '<div class="alert alert-success">✓ 成功导入 ' + d.imported + ' 条记录</div>';
        } else {
            div.innerHTML = '<div class="alert alert-danger">导入失败: ' + d.message + '</div>' +
                (d.errors ? '<div class="alert alert-warning" style="max-height:200px;overflow:auto;">' + d.errors.join('<br>') + '</div>' : '');
        }
    });
});
</script>
"""))

write("import_center/quality.html", ext("""
<div class="page-header"><h2>数据质量检查</h2><p>自动检测潜在的数据问题</p></div>

<div class="stats-grid">
    <div class="stat-card"><div class="label">总问题数</div><div class="value {% if quality.total_issues > 0 %}danger{% else %}success{% endif %}">{{ quality.total_issues }}</div></div>
    <div class="stat-card"><div class="label">严重</div><div class="value danger">{{ quality.by_severity['高'] }}</div></div>
    <div class="stat-card"><div class="label">中等</div><div class="value warning">{{ quality.by_severity['中'] }}</div></div>
    <div class="stat-card"><div class="label">轻微</div><div class="value">{{ quality.by_severity['低'] }}</div></div>
</div>

<!-- 表统计 -->
<div class="card">
    <div class="card-title">各表记录数</div>
    <table>
        <thead><tr><th>表名</th><th>记录数</th></tr></thead>
        <tbody>
            {% for name, cnt in table_counts.items() %}
            <tr><td><code>{{ name }}</code></td><td>{{ cnt }}</td></tr>
            {% endfor %}
        </tbody>
    </table>
</div>

{% if quality.issues %}
<div class="card">
    <div class="card-title">发现的问题</div>
    <table>
        <thead><tr><th>严重程度</th><th>类型</th><th>物品/位置</th><th>详情</th></tr></thead>
        <tbody>
            {% for issue in quality.issues %}
            <tr>
                <td>
                    {% if issue.severity == '高' %}<span class="badge badge-danger">严重</span>
                    {% elif issue.severity == '中' %}<span class="badge badge-warning">中等</span>
                    {% else %}<span class="badge badge-default">轻微</span>{% endif %}
                </td>
                <td>{{ issue.type }}</td>
                <td>{{ issue.item }}</td>
                <td class="text-sm">{{ issue.detail }}</td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
</div>
{% else %}
<div class="empty-state">
    <div class="icon">✅</div>
    <div class="title">数据质量检查通过</div>
    <div class="desc">未发现严重问题</div>
</div>
{% endif %}
"""))

# ============ 设置 ============
write("settings/index.html", ext("""
<div class="page-header"><h2>系统设置</h2><p>数据备份恢复、演示数据管理</p></div>

<!-- 数据库信息 -->
<div class="card">
    <div class="card-title">数据库</div>
    <div class="detail-grid">
        <div class="detail-item"><div class="label">数据库文件</div><div class="value" style="font-weight:normal; font-size:12px;">family_stock.db</div></div>
        <div class="detail-item"><div class="label">文件大小</div><div class="value">{{ db_size_mb }} MB</div></div>
        <div class="detail-item"><div class="label">位置</div><div class="value" style="font-weight:normal; font-size:11px; word-break:break-all;">{{ config.MAIN_DB }}</div></div>
    </div>
    <div style="margin-top:16px;">
        <form method="post" action="/settings/backup" style="display:inline;">
            <button type="submit" class="btn btn-primary">💾 立即备份</button>
        </form>
    </div>
</div>

<!-- 备份列表 -->
<div class="card">
    <div class="card-title">备份文件 ({{ backups|length }})</div>
    {% if backups %}
    <table>
        <thead><tr><th>文件名</th><th>大小</th><th>创建时间</th><th>操作</th></tr></thead>
        <tbody>
            {% for b in backups %}
            <tr>
                <td><code>{{ b.name }}</code></td>
                <td>{{ b.size_mb }} MB</td>
                <td>{{ b.mtime }}</td>
                <td>
                    <a href="/settings/backup/download/{{ b.name }}" class="btn btn-sm btn-secondary">下载</a>
                    <button class="btn btn-sm btn-danger" onclick="deleteBackup('{{ b.name }}')">删除</button>
                </td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
    {% else %}
    <div class="empty-state"><div class="icon">💾</div><div class="title">暂无备份</div></div>
    {% endif %}
</div>

<script>
function deleteBackup(name){
    if(confirm('确定删除备份 '+name+' ?')){
        fetch('/settings/backup/delete/'+name,{method:'POST'}).then(()=>location.reload());
    }
}
</script>
"""))

# ============ 错误页面 ============
write("error.html", """
{% extends 'base.html' %}
{% block title %}错误 {{ error_code }}{% endblock %}
{% block content %}
<div class="empty-state" style="padding:80px 20px;">
    <div class="icon" style="font-size:60px;">⚠️</div>
    <div class="title" style="font-size:20px;">{{ error_code }}</div>
    <div class="desc">{{ error_message }}</div>
    <div style="margin-top:20px;"><a href="{{ url_for('main.dashboard') }}" class="btn btn-primary">返回首页</a></div>
</div>
{% endblock %}
""")

print("全部模板生成完成！")
