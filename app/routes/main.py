"""主路由 - 总览/仪表盘"""
from flask import Blueprint, render_template, jsonify
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db import Database
from config import MAIN_DB
from app.services.inventory import InventoryService

main_bp = Blueprint('main', __name__)


@main_bp.route('/')
def dashboard():
    """总览仪表盘（不含价格、安全库存与补货建议）"""
    db = Database(MAIN_DB)
    inv_service = InventoryService(db)

    # 基础统计
    item_count = db.query_one("SELECT COUNT(*) as cnt FROM items WHERE is_active = 1")['cnt']
    all_stock = inv_service.get_all_stock()
    in_stock_count = sum(1 for s in all_stock if s['current_stock'] > 0)
    out_of_stock_count = sum(1 for s in all_stock if s['current_stock'] <= 0)
    usage_7d_count = db.query_one(
        """SELECT COUNT(*) as cnt FROM usage_records u
           JOIN items i ON u.item_id = i.item_id
           WHERE i.is_active = 1 AND date(u.used_at) >= date('now', '-7 days')"""
    )['cnt']

    # 近期消耗
    recent_usage = db.query(
        """SELECT u.*, i.name, i.unit
           FROM usage_records u JOIN items i ON u.item_id = i.item_id
           WHERE i.is_active = 1 AND u.used_at >= date('now', '-7 days')
           ORDER BY u.used_at DESC LIMIT 10"""
    )

    # 近期购买（不展示金额）
    recent_purchases = db.query(
        """SELECT p.purchase_id, p.purchase_date, p.quantity, p.unit,
                  p.expiry_date, i.name
           FROM purchase_batches p JOIN items i ON p.item_id = i.item_id
           WHERE i.is_active = 1 AND p.purchase_date >= date('now', '-14 days')
           ORDER BY p.purchase_date DESC LIMIT 10"""
    )

    # 临期/过期批次（仅展示）
    expiring_batches = [
        b for b in inv_service.check_expiring_items(30)
        if b['expiry_status'] in ('已过期', '即将过期')
    ][:10]

    # 近7天消耗记录数趋势（按记录次数，不跨单位相加），缺失日期补0
    raw_trend = db.query(
        """SELECT date(u.used_at) as day, COUNT(*) as cnt
           FROM usage_records u JOIN items i ON u.item_id = i.item_id
           WHERE i.is_active = 1 AND date(u.used_at) >= date('now', '-6 days')
           GROUP BY date(u.used_at)"""
    )
    trend_map = {r['day']: r['cnt'] for r in raw_trend}
    from datetime import datetime, timedelta
    today = datetime.now().date()
    consumption_trend = []
    for offset in range(6, -1, -1):
        day = (today - timedelta(days=offset)).strftime('%Y-%m-%d')
        consumption_trend.append({'day': day[5:], 'full_day': day, 'cnt': trend_map.get(day, 0)})

    # 近30天分类消耗记录数（避免跨单位相加）
    category_stats = db.query(
        """SELECT i.category, COUNT(*) as cnt
           FROM usage_records u JOIN items i ON u.item_id = i.item_id
           WHERE i.is_active = 1 AND date(u.used_at) >= date('now', '-30 days')
           GROUP BY i.category ORDER BY cnt DESC"""
    )
    max_cat = max([c['cnt'] for c in category_stats], default=0) or 1
    for c in category_stats:
        c['percent'] = round(c['cnt'] * 100 / max_cat)

    # 数据质量检查：有购买但无消耗
    data_issues = []
    items_no_usage = db.query(
        """SELECT i.name FROM items i WHERE i.is_active = 1
           AND NOT EXISTS (SELECT 1 FROM usage_records u WHERE u.item_id = i.item_id)
           AND EXISTS (SELECT 1 FROM purchase_batches p WHERE p.item_id = i.item_id)
           LIMIT 10"""
    )
    if items_no_usage:
        data_issues.append(f"以下物品有入库记录但无领用记录: {', '.join(x['name'] for x in items_no_usage)}")

    return render_template('dashboard.html',
                           item_count=item_count,
                           in_stock_count=in_stock_count,
                           out_of_stock_count=out_of_stock_count,
                           usage_7d_count=usage_7d_count,
                           recent_usage=recent_usage,
                           recent_purchases=recent_purchases,
                           expiring_batches=expiring_batches,
                           consumption_trend=consumption_trend,
                           category_stats=category_stats,
                           data_issues=data_issues)


@main_bp.route('/api/dashboard/stats')
def api_dashboard_stats():
    """仪表盘统计数据API"""
    db = Database(MAIN_DB)
    inv_service = InventoryService(db)

    all_stock = inv_service.get_all_stock()
    return jsonify({
        'item_count': len(all_stock),
        'in_stock_count': sum(1 for s in all_stock if s['current_stock'] > 0),
        'out_of_stock_count': sum(1 for s in all_stock if s['current_stock'] <= 0),
        'today_usage_count': db.query_one(
            """SELECT COUNT(*) as cnt FROM usage_records u
               JOIN items i ON u.item_id = i.item_id
               WHERE i.is_active = 1 AND date(u.used_at) = date('now')"""
        )['cnt']
    })
