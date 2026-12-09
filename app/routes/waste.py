"""闲置与临期页面 - 长期未使用物品 + 临期/过期批次"""
from flask import Blueprint, render_template, request
from datetime import datetime
from app.db import Database
from config import MAIN_DB
from app.services.inventory import InventoryService

waste_bp = Blueprint('waste', __name__)


@waste_bp.route('/')
def index():
    db = Database(MAIN_DB)
    inv = InventoryService(db)

    try:
        idle_days = int(request.args.get('idle_days', 60))
    except (TypeError, ValueError):
        idle_days = 60
    if idle_days not in (30, 60, 90, 180):
        idle_days = 60

    # 长时间没有领用、但仍有库存的物品
    idle_rows = db.query(
        """SELECT i.item_id, i.name, i.category, i.unit,
                  (SELECT MAX(u.used_at) FROM usage_records u WHERE u.item_id = i.item_id) as last_used
           FROM items i
           WHERE i.is_active = 1
             AND NOT EXISTS (
                 SELECT 1 FROM usage_records u
                 WHERE u.item_id = i.item_id AND date(u.used_at) >= date('now', ?)
             )
           ORDER BY i.category, i.name""",
        ('-%d days' % idle_days,)
    )
    idle_items = []
    for row in idle_rows:
        row['current_stock'] = inv.calculate_stock(row['item_id'])
        if row['current_stock'] > 0:
            idle_items.append(row)

    # 临期 / 过期批次
    batches = db.query(
        """SELECT pb.purchase_id, pb.item_id, pb.quantity, pb.unit, pb.expiry_date,
                  i.name
           FROM purchase_batches pb JOIN items i ON pb.item_id = i.item_id
           WHERE i.is_active = 1
             AND pb.expiry_date IS NOT NULL AND trim(pb.expiry_date) <> ''
             AND date(pb.expiry_date) <= date('now', '+30 days')
           ORDER BY pb.expiry_date"""
    )
    today = datetime.now().date()
    expired_batches, expiring_batches = [], []
    for b in batches:
        try:
            expiry = datetime.strptime(str(b['expiry_date'])[:10], '%Y-%m-%d').date()
        except (TypeError, ValueError):
            continue
        b['days_left'] = (expiry - today).days
        if expiry < today:
            b['expiry_status'] = '已过期'
            expired_batches.append(b)
        else:
            b['expiry_status'] = '即将过期'
            expiring_batches.append(b)

    return render_template('waste/index.html',
                           idle_items=idle_items,
                           idle_days=idle_days,
                           expired_batches=expired_batches,
                           expiring_batches=expiring_batches)
