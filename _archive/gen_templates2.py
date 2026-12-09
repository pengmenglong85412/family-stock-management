"""生成剩余模板"""
import os

BASE = r"C:\Users\PENG\Documents\Trae-CN\temp_20261209_01\templates"

def ext(content):
    return "{% extends 'base.html' %}\n{% block title %}{{ self.title() }}{% endblock %}\n{% block content %}" + content + "\n{% endblock %}"

def write(path, content):
    full = os.path.join(BASE, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"  ✓ {path}")

# ============ 购买记录 ============
write("purchases/list.html", """
{% extends 'base.html' %}
{% block title %}购买记录{% endblock %}
{% block content %}
<div class="page-header">
    <h2>购买记录</h2>
    <p>共 {{ total }} 条记录，总支出 ¥{{ total_cost }}</p>
</div>
<div class="toolbar">
    <a href="{{ url_for('purchases.add_purchase') }}" class="btn btn-primary">+ 新增购买</a>
    <input type="text" value="{{ search }}" placeholder="搜索..." class="form-control" style="width:200px;"
           onkeydown="if(event.key=='Enter')location.href='?search='+this.value">
</div>
<div class="table-wrap">
<table>
    <thead><tr><th>日期</th><th>物品</th><th>数量</th><th>单价</th><th>总额</th><th>保质期</th><th>备注</th></tr></thead>
    <tbody>
        {% for p in purchases %}
        <tr>
            <td>{{ p.purchase_date }}</td>
            <td>{{ p.item_name }}</td>
            <td>{{ p.quantity }} {{ p.unit }}</td>
            <td>¥{{ p.unit_price }}</td>
            <td><strong>¥{{ p.total_cost }}</strong></td>
            <td>{{ p.expiry_date or '未填写' }}</td>
            <td class="text-sm">{{ p.batch_note or '-' }}</td>
        </tr>
        {% endfor %}
    </tbody>
</table>
</div>
{% endblock %}
""")

write("purchases/form.html", """
{% extends 'base.html' %}
{% block title %}新增购买{% endblock %}
{% block content %}
<div class="page-header"><h2>新增购买记录</h2></div>
<form method="post" class="card">
    <div class="form-grid">
        <div class="form-group">
            <label>物品 *</label>
            <select name="item_id" id="itemSel" class="form-control" required onchange="updatePrice()">
                {% for it in items %}
                <option value="{{ it.item_id }}" data-price="{{ it.reference_unit_price }}">{{ it.name }} ({{ it.unit }})</option>
                {% endfor %}
            </select>
        </div>
        <div class="form-group">
            <label>购买日期 *</label>
            <input type="date" name="purchase_date" class="form-control" required>
        </div>
        <div class="form-group">
            <label>数量 *</label>
            <input type="number" step="0.01" name="quantity" class="form-control" required oninput="calc()">
        </div>
        <div class="form-group">
            <label>单价</label>
            <input type="number" step="0.01" name="unit_price" id="price" class="form-control" oninput="calc()">
        </div>
        <div class="form-group">
            <label>计量单位</label>
            <input type="text" name="unit" class="form-control" value="个">
        </div>
        <div class="form-group">
            <label>总金额（自动计算）</label>
            <input type="text" id="totalCost" class="form-control" disabled>
        </div>
        <div class="form-group">
            <label>保质期（选填）</label>
            <input type="date" name="expiry_date" class="form-control">
        </div>
        <div class="form-group" style="grid-column: span 2;">
            <label>备注</label>
            <input type="text" name="batch_note" class="form-control">
        </div>
    </div>
    <div style="margin-top:16px;"><button type="submit" class="btn btn-primary">保存</button></div>
</form>
<script>
function updatePrice(){
    const sel = document.getElementById('itemSel');
    const price = sel.options[sel.selectedIndex].dataset.price;
    if(price) document.getElementById('price').value = price;
    calc();
}
function calc(){
    const q = parseFloat(document.querySelector('[name=quantity]').value)||0;
    const p = parseFloat(document.getElementById('price').value)||0;
    document.getElementById('totalCost').value = (q*p).toFixed(2);
}
updatePrice();
</script>
{% endblock %}
""")

# ============ 消耗记录 ============
write("usage/list.html", """
{% extends 'base.html' %}
{% block title %}消耗记录{% endblock %}
{% block content %}
<div class="page-header"><h2>日常消耗记录</h2><p>共 {{ total }} 条记录</p></div>
<div class="toolbar">
    <a href="{{ url_for('usage.add_usage') }}" class="btn btn-primary">+ 新增消耗</a>
    <a href="{{ url_for('usage.waste_record') }}" class="btn btn-secondary">⚠️ 报损/浪费</a>
    <a href="{{ url_for('usage.return_record') }}" class="btn btn-secondary">↩️ 退货</a>
    <input type="text" value="{{ search }}" placeholder="搜索..." class="form-control" style="width:200px;"
           onkeydown="if(event.key=='Enter')location.href='?search='+this.value">
</div>
<div class="table-wrap">
<table>
    <thead><tr><th>时间</th><th>物品</th><th>数量</th><th>类型</th><th>备注</th></tr></thead>
    <tbody>
        {% for u in records %}
        <tr>
            <td>{{ u.used_at }}</td>
            <td>{{ u.item_name }}</td>
            <td>{{ u.quantity }} {{ u.unit }}</td>
            <td><span class="badge badge-default">{{ u.usage_type }}</span></td>
            <td class="text-sm">{{ u.note or '-' }}</td>
        </tr>
        {% endfor %}
    </tbody>
</table>
</div>
{% endblock %}
""")

write("usage/form.html", """
{% extends 'base.html' %}
{% block title %}新增消耗{% endblock %}
{% block content %}
<div class="page-header"><h2>记录日常消耗</h2></div>
<form method="post" class="card">
    <div class="form-grid">
        <div class="form-group">
            <label>物品 *</label>
            <select name="item_id" class="form-control" required>
                {% for it in items %}<option value="{{ it.item_id }}">{{ it.name }} ({{ it.unit }})</option>{% endfor %}
            </select>
        </div>
        <div class="form-group">
            <label>消耗时间 *</label>
            <input type="datetime-local" name="used_at" class="form-control" required>
        </div>
        <div class="form-group">
            <label>数量 *</label>
            <input type="number" step="0.01" name="quantity" class="form-control" required>
        </div>
        <div class="form-group">
            <label>类型</label>
            <select name="usage_type" class="form-control">
                <option value="日常使用">日常使用</option>
                <option value="烹饪使用">烹饪使用</option>
                <option value="清洁使用">清洁使用</option>
                <option value="其他">其他</option>
            </select>
        </div>
        <div class="form-group" style="grid-column: span 2;">
            <label>备注</label>
            <input type="text" name="note" class="form-control">
        </div>
    </div>
    <div style="margin-top:16px;"><button type="submit" class="btn btn-primary">保存</button></div>
</form>
<script>document.querySelector('[name=used_at]').value = new Date().toISOString().slice(0,16);</script>
{% endblock %}
""")

write("usage/waste.html", """
{% extends 'base.html' %}
{% block title %}报损/浪费记录{% endblock %}
{% block content %}
<div class="page-header"><h2>食品报损 / 浪费记录</h2></div>
<div style="display:grid; grid-template-columns: 1fr 1fr; gap:16px;">
    <form method="post" class="card" id="wasteForm">
        <div class="card-title">新增报损</div>
        <div class="form-grid">
            <div class="form-group">
                <label>物品 *</label>
                <select name="item_id" class="form-control" required>
                    {% for it in items %}<option value="{{ it.item_id }}">{{ it.name }} ({{ it.unit }})</option>{% endfor %}
                </select>
            </div>
            <div class="form-group">
                <label>日期</label>
                <input type="date" name="waste_date" class="form-control">
            </div>
            <div class="form-group">
                <label>数量 *</label>
                <input type="number" step="0.01" name="quantity" class="form-control" required>
            </div>
            <div class="form-group">
                <label>原因</label>
                <select name="reason" class="form-control">
                    <option>过期变质</option><option>购买过量</option><option>烹饪过量</option><option>其他</option>
                </select>
            </div>
        </div>
        <div style="margin-top:12px;"><button type="submit" class="btn btn-danger">保存报损</button></div>
    </form>
    <div class="card">
        <div class="card-title">近期报损 ({{ wastes|length }})</div>
        {% if wastes %}
        <table>
            <thead><tr><th>日期</th><th>物品</th><th>数量</th><th>估计成本</th><th>原因</th></tr></thead>
            <tbody>
                {% for w in wastes[:15] %}
                <tr>
                    <td>{{ w.waste_date }}</td>
                    <td>{{ w.name }}</td>
                    <td>{{ w.quantity }} {{ w.unit }}</td>
                    <td class="text-danger">¥{{ w.estimated_cost }}</td>
                    <td>{{ w.reason }}</td>
                </tr>
                {% endfor %}
            </tbody>
        </table>
        {% else %}<div class="empty-state"><div class="icon">✅</div><div class="title">暂无报损记录</div></div>{% endif %}
    </div>
</div>
<script>
document.getElementById('wasteForm').addEventListener('submit', function(e){
    e.preventDefault();
    const fd = new FormData(this);
    fetch('',{method:'POST',body:fd}).then(r=>r.json()).then(d=>{alert(d.message);location.reload();});
});
</script>
{% endblock %}
""")

write("usage/return.html", """
{% extends 'base.html' %}
{% block title %}退货记录{% endblock %}
{% block content %}
<div class="page-header"><h2>退货记录</h2></div>
<div style="display:grid; grid-template-columns: 1fr 1fr; gap:16px;">
    <form method="post" class="card" id="returnForm">
        <div class="card-title">新增退货</div>
        <div class="form-grid">
            <div class="form-group">
                <label>物品 *</label>
                <select name="item_id" class="form-control" required>
                    {% for it in items %}<option value="{{ it.item_id }}">{{ it.name }} ({{ it.unit }})</option>{% endfor %}
                </select>
            </div>
            <div class="form-group">
                <label>日期</label>
                <input type="date" name="return_date" class="form-control">
            </div>
            <div class="form-group">
                <label>数量</label>
                <input type="number" step="0.01" name="quantity" class="form-control">
            </div>
            <div class="form-group">
                <label>退款金额</label>
                <input type="number" step="0.01" name="refund_amount" class="form-control">
            </div>
            <div class="form-group" style="grid-column: span 2;">
                <label>原因</label>
                <select name="reason" class="form-control">
                    <option>质量问题</option><option>临近保质期</option><option>购买失误</option><option>其他</option>
                </select>
            </div>
        </div>
        <div style="margin-top:12px;"><button type="submit" class="btn btn-secondary">保存</button></div>
    </form>
    <div class="card">
        <div class="card-title">历史退货 ({{ returns|length }})</div>
        {% if returns %}
        <table>
            <thead><tr><th>日期</th><th>物品</th><th>数量</th><th>退款</th></tr></thead>
            <tbody>
                {% for r in returns[:15] %}
                <tr><td>{{ r.return_date }}</td><td>{{ r.name }}</td><td>{{ r.quantity }} {{ r.unit }}</td><td>¥{{ r.refund_amount }}</td></tr>
                {% endfor %}
            </tbody>
        </table>
        {% else %}<div class="empty-state"><div class="icon">📦</div><div class="title">暂无退货记录</div></div>{% endif %}
    </div>
</div>
<script>
document.getElementById('returnForm').addEventListener('submit', function(e){
    e.preventDefault();
    fetch('',{method:'POST',body:new FormData(this)}).then(r=>r.json()).then(d=>{alert(d.message);location.reload();});
});
</script>
{% endblock %}
""")

print("购买/消耗模板完成")
