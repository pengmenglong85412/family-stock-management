"""库存路由 - 列表已合并到物品与库存页"""
from flask import Blueprint, render_template, request, jsonify, redirect, url_for
from uuid import uuid4
from app.db import Database
from config import MAIN_DB
from app.services.inventory import InventoryService, is_discrete_unit, normalize_quantity

inventory_bp = Blueprint('inventory', __name__)


@inventory_bp.route('/')
def stock_list():
    """库存列表已合并到物品与库存"""
    return redirect(url_for('items.list_items'))


@inventory_bp.route('/adjust', methods=['GET', 'POST'])
def adjust_stock():
    """库存调整（盘点）"""
    db = Database(MAIN_DB)
    inv = InventoryService(db)

    if request.method == 'POST':
        data = request.form
        item_id = data.get('item_id')
        item = db.query_one("SELECT name, unit FROM items WHERE item_id=?", (item_id,))
        if not item:
            return jsonify({'success': False, 'message': '物品不存在'}), 400

        try:
            new_qty = float(data.get('new_quantity', 0))
        except (TypeError, ValueError):
            return jsonify({'success': False, 'message': '数量格式不正确'}), 400
        if new_qty < 0:
            return jsonify({'success': False, 'message': '数量不能为负数'}), 400
        if is_discrete_unit(item['unit']) and abs(new_qty - round(new_qty)) > 1e-6:
            return jsonify({'success': False,
                            'message': '该物品单位为「%s」，请填写整数' % item['unit']}), 400
        new_qty = normalize_quantity(new_qty, item['unit'])

        reason = data.get('reason', '')
        adjust_type = '盘点调整'

        current = inv.calculate_stock(item_id)
        delta = new_qty - current

        from datetime import datetime
        adjust_id = 'AD' + uuid4().hex[:12].upper()

        db.execute("""
            INSERT INTO inventory_adjustments
            (adjust_id, item_id, item_name, adjust_date, adjust_type,
             before_quantity, after_quantity, delta_quantity, reason, note, is_demo_data)
            VALUES (?,?,?,?,?,?,?,?,?,?,0)
        """, (adjust_id, item_id, item['name'],
              datetime.now().strftime('%Y-%m-%d'), adjust_type,
              current, new_qty, delta, reason, ''))

        return jsonify({'success': True,
                        'message': '库存已调整为 %s %s' % (new_qty, item['unit'])})

    items = db.query("SELECT item_id, name, unit, category FROM items WHERE is_active = 1 ORDER BY name")
    return render_template('inventory/adjust.html', items=items)


@inventory_bp.route('/opening', methods=['GET', 'POST'])
def opening_inventory():
    """期初库存录入"""
    db = Database(MAIN_DB)

    if request.method == 'POST':
        data = request.form
        from datetime import datetime
        opening_id = 'OI' + uuid4().hex[:12].upper()

        item_id = data.get('item_id')
        item = db.query_one("SELECT name, unit FROM items WHERE item_id=?", (item_id,))
        if not item:
            return jsonify({'success': False, 'message': '物品不存在'}), 400

        try:
            qty = float(data.get('quantity', 0))
        except (TypeError, ValueError):
            return jsonify({'success': False, 'message': '数量格式不正确'}), 400
        if qty <= 0:
            return jsonify({'success': False, 'message': '数量必须大于 0'}), 400
        if is_discrete_unit(item['unit']) and abs(qty - round(qty)) > 1e-6:
            return jsonify({'success': False,
                            'message': '该物品单位为「%s」，请填写整数' % item['unit']}), 400
        qty = normalize_quantity(qty, item['unit'])

        db.execute("""
            INSERT INTO opening_inventories
            (opening_id, item_id, item_name, opening_date, quantity, unit,
             source, note, is_demo_data)
            VALUES (?,?,?,?,?,?,?,?,0)
        """, (opening_id, item_id, item['name'],
              data.get('opening_date', datetime.now().strftime('%Y-%m-%d')),
              qty, item['unit'],
              data.get('source', '家庭现有物资盘点录入'),
              data.get('note', '')))

        return jsonify({'success': True, 'message': '期初库存已录入'})

    items = db.query("SELECT item_id, name, unit, category FROM items WHERE is_active = 1 ORDER BY name")
    openings = db.query("""
        SELECT oi.*, i.name FROM opening_inventories oi
        JOIN items i ON oi.item_id = i.item_id
        ORDER BY oi.opening_date DESC LIMIT 50
    """)

    return render_template('inventory/opening.html', items=items, openings=openings)


@inventory_bp.route('/history/<item_id>')
def stock_history(item_id):
    """库存变化历史"""
    db = Database(MAIN_DB)
    inv = InventoryService(db)
    item = db.query_one("SELECT * FROM items WHERE item_id=?", (item_id,))
    if not item:
        return redirect(url_for('items.list_items'))

    history = inv.get_stock_history(item_id, 90)
    current = inv.calculate_stock(item_id)

    # 所有变动流水
    flows = []
    for table, typ, sign in [('opening_inventories', '期初入库', 1),
                              ('purchase_batches', '购买入库', 1),
                              ('usage_records', '日常消耗', -1),
                              ('waste_records', '食品报损', -1),
                              ('return_records', '退货出库', -1)]:
        date_col = 'opening_date' if table == 'opening_inventories' else \
                   'purchase_date' if table == 'purchase_batches' else \
                   'used_at' if table == 'usage_records' else \
                   'waste_date' if table == 'waste_records' else 'return_date'
        qty_col = 'quantity'
        rows = db.query(f"SELECT {date_col} as date, {qty_col} as qty, '{typ}' as type FROM {table} WHERE item_id=? ORDER BY {date_col} DESC LIMIT 50", (item_id,))
        for r in rows:
            r['qty'] = round(r['qty'] * sign, 3)
            flows.append(r)

    flows.sort(key=lambda x: x['date'], reverse=True)

    return render_template('inventory/history.html',
                           item=item, current_stock=current,
                           history=history, flows=flows[:50])
