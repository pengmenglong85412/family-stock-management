"""物品管理路由"""
from flask import Blueprint, render_template, request, jsonify, redirect, url_for
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db import Database
from config import MAIN_DB
from app.services.inventory import InventoryService, is_discrete_unit, normalize_quantity
from datetime import datetime
from uuid import uuid4

items_bp = Blueprint('items', __name__)

CATEGORIES = ['食品', '日用品', '家庭用品', '学习办公用品', '其他']

# 与物品存在历史关联的表（存在任一记录即不允许物理删除）
RELATED_TABLES = [
    'opening_inventories',
    'purchase_batches',
    'usage_records',
    'waste_records',
    'return_records',
    'inventory_adjustments',
    'recipe_ingredients',
]


def _related_count(db, item_id):
    """统计物品的历史关联记录数"""
    total = 0
    for table in RELATED_TABLES:
        row = db.query_one(
            "SELECT COUNT(*) as cnt FROM %s WHERE item_id = ?" % table, (item_id,)
        )
        total += row['cnt'] if row else 0
    return total


@items_bp.route('/')
def list_items():
    """物品列表"""
    db = Database(MAIN_DB)
    search = request.args.get('search', '').strip()
    category = request.args.get('category', '')
    status = request.args.get('status', '')
    view = request.args.get('view', 'table')
    page = max(1, int(request.args.get('page', 1)))
    page_size = 20

    sql = "SELECT * FROM items WHERE 1=1"
    params = []

    if search:
        sql += " AND (name LIKE ? OR alias LIKE ?)"
        params.extend([f'%{search}%', f'%{search}%'])
    if category:
        sql += " AND category = ?"
        params.append(category)
    if status == 'active':
        sql += " AND is_active = 1"
    elif status == 'inactive':
        sql += " AND is_active = 0"

    sql += " ORDER BY is_active DESC, category, name"

    all_items = db.query(sql, params)

    total = len(all_items)
    start = (page - 1) * page_size
    items_page = all_items[start:start + page_size]

    from app.services.inventory import InventoryService
    inv_service = InventoryService(db)
    for item in items_page:
        item['current_stock'] = inv_service.calculate_stock(item['item_id'])
        item['is_discrete'] = is_discrete_unit(item['unit'])

    categories = db.query("SELECT DISTINCT category FROM items ORDER BY category")

    return render_template('items/list.html',
                           items=items_page,
                           categories=[c['category'] for c in categories],
                           selected_category=category,
                           search=search,
                           status=status,
                           view=view,
                           page=page,
                           total=total,
                           page_size=page_size,
                           categories_list=CATEGORIES)


@items_bp.route('/frequent')
def frequent_items():
    """常用物品快捷区"""
    db = Database(MAIN_DB)
    inv = InventoryService(db)

    items = db.query(
        """SELECT i.item_id, i.name, i.category, i.unit,
                  COUNT(u.usage_id) as use_count
           FROM items i
           LEFT JOIN usage_records u
                  ON u.item_id = i.item_id AND date(u.used_at) >= date('now', '-30 days')
           WHERE i.is_active = 1
           GROUP BY i.item_id
           ORDER BY use_count DESC, i.name
           LIMIT 12"""
    )
    for it in items:
        it['current_stock'] = inv.calculate_stock(it['item_id'])
        it['is_discrete'] = is_discrete_unit(it['unit'])

    return render_template('items/frequent.html', items=items)


def _parse_quantity(raw, unit):
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None, '数量格式不正确'
    if value <= 0:
        return None, '数量必须大于 0'
    if is_discrete_unit(unit) and abs(value - round(value)) > 1e-6:
        return None, '该物品单位为「%s」，请填写整数' % unit
    return normalize_quantity(value, unit), None


@items_bp.route('/<item_id>/inbound', methods=['POST'])
def quick_inbound(item_id):
    """物品行内快捷入库"""
    db = Database(MAIN_DB)
    item = db.query_one("SELECT name, unit FROM items WHERE item_id = ?", (item_id,))
    if not item:
        return jsonify({'success': False, 'message': '物品不存在'}), 404

    payload = request.get_json(silent=True) or request.form
    qty, err = _parse_quantity(payload.get('quantity'), item['unit'])
    if err:
        return jsonify({'success': False, 'message': err}), 400

    db.execute("""
        INSERT INTO purchase_batches
        (purchase_id, item_id, item_name, purchase_date, quantity, unit,
         production_date, expiry_date, batch_note, is_demo_data)
        VALUES (?,?,?,?,?,?,?,?,?,0)
    """, ('P' + uuid4().hex[:12].upper(), item_id, item['name'],
          payload.get('date') or datetime.now().strftime('%Y-%m-%d'),
          qty, item['unit'],
          payload.get('production_date', ''), payload.get('expiry_date', ''),
          payload.get('note', '快捷入库')))

    stock = InventoryService(db).calculate_stock(item_id)
    return jsonify({'success': True, 'message': '已入库 %s %s' % (qty, item['unit']),
                    'new_stock': stock})


@items_bp.route('/<item_id>/consume', methods=['POST'])
def quick_consume(item_id):
    """物品行内快捷领用"""
    db = Database(MAIN_DB)
    item = db.query_one("SELECT name, unit FROM items WHERE item_id = ?", (item_id,))
    if not item:
        return jsonify({'success': False, 'message': '物品不存在'}), 404

    payload = request.get_json(silent=True) or request.form
    qty, err = _parse_quantity(payload.get('quantity'), item['unit'])
    if err:
        return jsonify({'success': False, 'message': err}), 400

    inv = InventoryService(db)
    current = inv.calculate_stock(item_id)
    if qty > current + 1e-6:
        return jsonify({'success': False,
                        'message': '当前库存 %s %s，不足以领用 %s。' % (current, item['unit'], qty)}), 400

    db.execute("""
        INSERT INTO usage_records
        (usage_id, item_id, item_name, used_at, quantity, unit,
         usage_type, recipe_id, note, is_demo_data)
        VALUES (?,?,?,?,?,?,?,?,?,0)
    """, ('U' + uuid4().hex[:12].upper(), item_id, item['name'],
          payload.get('date') or datetime.now().strftime('%Y-%m-%d %H:%M'),
          qty, item['unit'], '日常领用', '',
          payload.get('note', '快捷领用')))

    stock = inv.calculate_stock(item_id)
    return jsonify({'success': True, 'message': '已领用 %s %s' % (qty, item['unit']),
                    'new_stock': stock})


def _next_item_id(db):
    row = db.query_one(
        "SELECT MAX(CAST(SUBSTR(item_id, 2) AS INTEGER)) as max_id "
        "FROM items WHERE item_id LIKE 'I%'"
    )
    return "I%03d" % ((row['max_id'] or 0) + 1)


@items_bp.route('/add', methods=['GET', 'POST'])
def add_item():
    """新增物品（仅名称/分类/单位为必填）"""
    if request.method == 'POST':
        db = Database(MAIN_DB)
        data = request.form

        name = (data.get('name') or '').strip()
        category = (data.get('category') or '').strip()
        unit = (data.get('unit') or '').strip()

        if not name or not category or not unit:
            return render_template('items/form.html', error='物品名称、分类、计量单位为必填项。',
                                   item=None, categories=CATEGORIES), 400

        try:
            db.execute("""
                INSERT INTO items (item_id, name, category, unit, specification,
                                   storage_note, alias, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1)
            """, (
                _next_item_id(db), name, category, unit,
                (data.get('specification') or '').strip(),
                (data.get('storage_note') or '').strip(),
                (data.get('alias') or '').strip(),
            ))
            return redirect(url_for('items.list_items'))
        except Exception as e:
            return render_template('items/form.html', error=str(e), item=None,
                                   categories=CATEGORIES), 400

    return render_template('items/form.html', item=None, categories=CATEGORIES)


@items_bp.route('/<item_id>/edit', methods=['GET', 'POST'])
def edit_item(item_id):
    """编辑物品"""
    db = Database(MAIN_DB)

    if request.method == 'POST':
        data = request.form
        name = (data.get('name') or '').strip()
        category = (data.get('category') or '').strip()
        unit = (data.get('unit') or '').strip()

        if not name or not category or not unit:
            item = db.query_one("SELECT * FROM items WHERE item_id = ?", (item_id,))
            return render_template('items/form.html', error='物品名称、分类、计量单位为必填项。',
                                   item=item, categories=CATEGORIES), 400

        try:
            db.execute("""
                UPDATE items SET name=?, category=?, unit=?, specification=?,
                                storage_note=?, alias=?
                WHERE item_id=?
            """, (
                name, category, unit,
                (data.get('specification') or '').strip(),
                (data.get('storage_note') or '').strip(),
                (data.get('alias') or '').strip(),
                item_id
            ))
            return redirect(url_for('items.list_items'))
        except Exception as e:
            item = db.query_one("SELECT * FROM items WHERE item_id = ?", (item_id,))
            return render_template('items/form.html', error=str(e), item=item,
                                   categories=CATEGORIES), 400

    item = db.query_one("SELECT * FROM items WHERE item_id = ?", (item_id,))
    return render_template('items/form.html', item=item, categories=CATEGORIES)


def _delete_only(db, item_id):
    """物理删除无历史关联的物品；有历史则拒绝删除。
    返回 (结果, 原因)，结果取值：missing / has_history / deleted"""
    if not db.query_one("SELECT item_id FROM items WHERE item_id = ?", (item_id,)):
        return 'missing', '物品不存在'
    related = _related_count(db, item_id)
    if related > 0:
        return 'has_history', '该物品有 %d 条历史记录，无法删除；如需隐藏请使用「停用」（可随时恢复）' % related
    db.execute("DELETE FROM items WHERE item_id = ?", (item_id,))
    return 'deleted', '已删除'


@items_bp.route('/<item_id>/delete', methods=['POST'])
def delete_item(item_id):
    """删除无历史关联的物品；有历史记录时拒绝并提示改用停用"""
    db = Database(MAIN_DB)
    result, message = _delete_only(db, item_id)
    if result == 'missing':
        return jsonify({'success': False, 'action': result, 'message': message}), 404
    if result == 'has_history':
        return jsonify({'success': False, 'action': result, 'message': message}), 409
    return jsonify({'success': True, 'action': result, 'message': message})


def _set_active(db, item_id, active):
    """启用/停用物品，返回 (结果, 提示)"""
    if not db.query_one("SELECT item_id FROM items WHERE item_id = ?", (item_id,)):
        return 'missing', '物品不存在'
    db.execute("UPDATE items SET is_active = ? WHERE item_id = ?", (1 if active else 0, item_id))
    return ('activated' if active else 'deactivated'), ('已启用' if active else '已停用（历史记录保留）')


@items_bp.route('/<item_id>/deactivate', methods=['POST'])
def deactivate_item(item_id):
    db = Database(MAIN_DB)
    result, message = _set_active(db, item_id, False)
    if result == 'missing':
        return jsonify({'success': False, 'message': message}), 404
    return jsonify({'success': True, 'action': result, 'message': message})


@items_bp.route('/<item_id>/activate', methods=['POST'])
def activate_item(item_id):
    db = Database(MAIN_DB)
    result, message = _set_active(db, item_id, True)
    if result == 'missing':
        return jsonify({'success': False, 'message': message}), 404
    return jsonify({'success': True, 'action': result, 'message': message})


def _normalize_ids(payload):
    ids = payload.get('ids') or request.form.getlist('ids')
    return [str(i).strip() for i in ids if str(i).strip()]


@items_bp.route('/batch/preview', methods=['POST'])
def batch_preview():
    """批量删除前预览：可删除 / 有历史不可删除 / 不存在"""
    db = Database(MAIN_DB)
    payload = request.get_json(silent=True) or request.form
    ids = _normalize_ids(payload)
    deletable = has_history = missing = 0
    for item_id in ids:
        if not db.query_one("SELECT item_id FROM items WHERE item_id = ?", (item_id,)):
            missing += 1
        elif _related_count(db, item_id) > 0:
            has_history += 1
        else:
            deletable += 1
    return jsonify({'success': True, 'deletable': deletable,
                    'has_history': has_history, 'missing': missing})


@items_bp.route('/batch', methods=['POST'])
def batch_operation():
    """批量删除/停用/启用物品"""
    db = Database(MAIN_DB)
    payload = request.get_json(silent=True) or {}
    ids = _normalize_ids(payload)
    action = payload.get('action') or request.form.get('action') or 'delete'

    if not ids:
        return jsonify({'success': False, 'message': '请先选择要操作的物品。'}), 400
    if action not in ('delete', 'deactivate', 'activate'):
        return jsonify({'success': False, 'message': '不支持的批量操作。'}), 400

    deleted, deactivated, activated, skipped_history, missing, failed = 0, 0, 0, 0, 0, []
    for item_id in ids:
        try:
            if action == 'deactivate':
                result, _ = _set_active(db, item_id, False)
                if result == 'missing':
                    missing += 1
                else:
                    deactivated += 1
            elif action == 'activate':
                result, _ = _set_active(db, item_id, True)
                if result == 'missing':
                    missing += 1
                else:
                    activated += 1
            else:
                result, _ = _delete_only(db, item_id)
                if result == 'deleted':
                    deleted += 1
                elif result == 'has_history':
                    skipped_history += 1
                else:
                    missing += 1
        except Exception as e:
            failed.append(f'{item_id}: {e}')

    parts = []
    if deleted:
        parts.append('删除 %d 个' % deleted)
    if deactivated:
        parts.append('停用 %d 个' % deactivated)
    if activated:
        parts.append('启用 %d 个' % activated)
    if skipped_history:
        parts.append('%d 个有历史记录未删除（可改用批量停用）' % skipped_history)
    if missing:
        parts.append('未找到 %d 个' % missing)
    if failed:
        parts.append('失败 %d 个' % len(failed))

    if action == 'delete' and deleted == 0:
        message = '未删除任何物品：' + ('，'.join(parts) if parts else '没有变化')
    else:
        message = '批量操作完成：' + ('，'.join(parts) if parts else '没有变化')

    return jsonify({
        'success': len(failed) == 0,
        'deleted': deleted,
        'deactivated': deactivated,
        'activated': activated,
        'skipped_history': skipped_history,
        'missing': missing,
        'failed': failed,
        'message': message,
    })


@items_bp.route('/<item_id>/detail')
def item_detail(item_id):
    """物品详情"""
    db = Database(MAIN_DB)
    from app.services.inventory import InventoryService, PredictionService

    item = db.query_one("SELECT * FROM items WHERE item_id = ?", (item_id,))
    if not item:
        return redirect(url_for('items.list_items'))

    inv_service = InventoryService(db)
    pred_service = PredictionService(db)

    current_stock = inv_service.calculate_stock(item_id)
    purchases = db.query(
        """SELECT purchase_id, purchase_date, quantity, unit, production_date,
                  expiry_date, batch_note
           FROM purchase_batches WHERE item_id = ? ORDER BY purchase_date DESC LIMIT 10""",
        (item_id,)
    )
    usages = db.query(
        """SELECT usage_id, used_at, quantity, unit, usage_type, note
           FROM usage_records WHERE item_id = ? ORDER BY used_at DESC LIMIT 10""",
        (item_id,)
    )

    from datetime import datetime
    today = datetime.now().date()
    for p in purchases:
        p['expiry_status'] = '未填写'
        if p.get('expiry_date'):
            try:
                expiry = datetime.strptime(p['expiry_date'][:10], '%Y-%m-%d').date()
                p['expiry_status'] = '已过期' if expiry < today else '未过期'
            except (ValueError, TypeError):
                p['expiry_status'] = '未填写'

    prediction = pred_service.predict_weighted(item_id, 30)
    exhaustion = pred_service.get_exhaustion(item_id, current_stock) if current_stock > 0 else None

    history_map = pred_service.get_daily_consumption(item_id, 90)
    discrete = is_discrete_unit(item['unit'])
    history = [
        {'date': k, 'qty': (int(round(v)) if discrete else v)}
        for k, v in sorted(history_map.items())
    ]

    monthly_rows = db.query(
        """SELECT substr(used_at, 1, 7) as month, ROUND(SUM(quantity), 3) as total
           FROM usage_records WHERE item_id = ?
           GROUP BY substr(used_at, 1, 7) ORDER BY month DESC LIMIT 6""",
        (item_id,)
    )
    monthly = []
    for row in reversed(monthly_rows):
        monthly.append({
            'month': row['month'],
            'total': (int(round(row['total'])) if discrete else row['total'])
        })

    return render_template('items/detail.html',
                           item=item,
                           current_stock=current_stock,
                           purchases=purchases,
                           usages=usages,
                           prediction=prediction,
                           exhaustion=exhaustion,
                           history=history,
                           monthly=monthly,
                           has_related=_related_count(db, item_id) > 0)


@items_bp.route('/api/search')
def api_search_items():
    """物品搜索API"""
    db = Database(MAIN_DB)
    keyword = request.args.get('q', '')
    items = db.query(
        """SELECT item_id, name, category, unit FROM items
           WHERE is_active = 1 AND (name LIKE ? OR alias LIKE ?)
           LIMIT 20""",
        (f'%{keyword}%', f'%{keyword}%')
    )
    return jsonify(items)
