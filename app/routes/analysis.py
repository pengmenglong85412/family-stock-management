"""数据分析路由 - 以单个物品为核心"""
from flask import Blueprint, render_template, request, jsonify
from datetime import datetime, timedelta, date
from collections import defaultdict
from calendar import monthrange
from app.db import Database
from config import MAIN_DB
from app.services.inventory import InventoryService, is_discrete_unit

analysis_bp = Blueprint('analysis', __name__)

RANGE_OPTIONS = [7, 30, 90, 180, 365]
AGG_OPTIONS = [('day', '按日'), ('week', '按周'), ('month', '按月')]
DAILY_CATEGORIES = ('食品',)


def _build_series(records, start, end, agg):
    """按日/周/月聚合消耗量，并补齐缺失区间"""
    buckets = defaultdict(float)
    for r in records:
        try:
            d = datetime.strptime(str(r['used_at'])[:10], '%Y-%m-%d').date()
        except (ValueError, TypeError):
            continue
        if agg == 'day':
            key = d.strftime('%Y-%m-%d')
        elif agg == 'week':
            monday = d - timedelta(days=d.weekday())
            key = monday.strftime('%Y-%m-%d')
        else:
            key = d.strftime('%Y-%m')
        buckets[key] += r['quantity']

    labels, values = [], []
    if agg == 'day':
        cur = start
        while cur <= end:
            key = cur.strftime('%Y-%m-%d')
            labels.append(key[5:])
            values.append(round(buckets.get(key, 0), 4))
            cur += timedelta(days=1)
    elif agg == 'week':
        cur = start - timedelta(days=start.weekday())
        last = end - timedelta(days=end.weekday())
        while cur <= last:
            key = cur.strftime('%Y-%m-%d')
            labels.append(key[5:])
            values.append(round(buckets.get(key, 0), 4))
            cur += timedelta(days=7)
    else:
        cur = date(start.year, start.month, 1)
        last = date(end.year, end.month, 1)
        while cur <= last:
            key = cur.strftime('%Y-%m')
            labels.append(key)
            values.append(round(buckets.get(key, 0), 4))
            if cur.month == 12:
                cur = date(cur.year + 1, 1, 1)
            else:
                cur = date(cur.year, cur.month + 1, 1)
    return labels, values


def _monthly_series(db, item_id, months=12):
    today = datetime.now().date()
    labels, values = [], []
    for offset in range(months - 1, -1, -1):
        year = today.year
        month = today.month - offset
        while month <= 0:
            month += 12
            year -= 1
        first = date(year, month, 1)
        last = date(year, month, monthrange(year, month)[1])
        row = db.query_one(
            """SELECT COALESCE(SUM(quantity), 0) as total
               FROM usage_records
               WHERE original_item_id = ? AND date(used_at) >= date(?) AND date(used_at) <= date(?)""",
            (item_id, first.strftime('%Y-%m-%d'), last.strftime('%Y-%m-%d'))
        )
        labels.append('%d-%02d' % (year, month))
        values.append(round(row['total'] if row else 0, 4))
    return labels, values


@analysis_bp.route('/')
def consumption_analysis():
    db = Database(MAIN_DB)
    inv = InventoryService(db)

    items = db.query(
        """SELECT item_id, name, unit, category, is_active, 0 AS is_deleted
           FROM items"""
    )
    snapshot_rows = db.query(
        """SELECT u.original_item_id AS item_id, u.item_name AS name,
                  u.unit, u.item_category AS category
           FROM usage_records u
           WHERE TRIM(COALESCE(u.original_item_id, '')) <> ''
             AND NOT EXISTS (
                 SELECT 1 FROM items i WHERE i.item_id = u.original_item_id
             )
           ORDER BY u.used_at, u.rowid"""
    )
    deleted_items = {}
    for row in snapshot_rows:
        row['is_active'] = 0
        row['is_deleted'] = 1
        deleted_items[row['item_id']] = row
    items.extend(deleted_items.values())
    items.sort(key=lambda x: (
        0 if x['category'] in DAILY_CATEGORIES else 1, x['category'], x['name']))

    requested_id = request.args.get('item_id', '')
    item = next((x for x in items if x['item_id'] == requested_id), None)
    if not item and items:
        item = items[0]
    item_id = item['item_id'] if item else ''

    analysis = None
    monthly_labels, monthly_values = [], []

    if item:
        is_daily = item['category'] in DAILY_CATEGORIES
        default_days = 30 if is_daily else 90
        default_agg = 'day' if is_daily else 'week'

        try:
            days = int(request.args.get('days', default_days))
        except (TypeError, ValueError):
            days = default_days
        if days not in RANGE_OPTIONS:
            days = default_days

        agg = request.args.get('agg', default_agg)
        if agg not in ('day', 'week', 'month'):
            agg = default_agg

        end = datetime.now().date()
        start = end - timedelta(days=days - 1)

        records = db.query(
            """SELECT usage_id, used_at, quantity, unit, usage_type, note
               FROM usage_records
               WHERE original_item_id = ? AND date(used_at) >= date(?) AND date(used_at) <= date(?)
               ORDER BY used_at DESC""",
            (item['item_id'], start.strftime('%Y-%m-%d'), end.strftime('%Y-%m-%d'))
        )
        total_qty = sum(r['quantity'] for r in records)
        record_count = len(records)
        last_used = db.query_one(
            "SELECT MAX(used_at) as last_used FROM usage_records WHERE original_item_id = ?",
            (item['item_id'],)
        )['last_used']

        # 上一周期对比
        prev_end = start - timedelta(days=1)
        prev_start = prev_end - timedelta(days=days - 1)
        prev_row = db.query_one(
            """SELECT COALESCE(SUM(quantity), 0) as total, COUNT(*) as cnt
               FROM usage_records
               WHERE original_item_id = ? AND date(used_at) >= date(?) AND date(used_at) <= date(?)""",
            (item['item_id'], prev_start.strftime('%Y-%m-%d'), prev_end.strftime('%Y-%m-%d'))
        )
        prev_total = prev_row['total'] if prev_row else 0
        if is_discrete_unit(item['unit']):
            prev_total = round(prev_total)
        if prev_total > 0:
            change_pct = round((total_qty - prev_total) * 100 / prev_total, 1)
            change_text = ('%+.1f%%' % change_pct)
            change_class = 'danger' if change_pct > 0 else ('success' if change_pct < 0 else '')
        else:
            change_pct = None
            change_text = '数据不足'
            change_class = 'text-muted'

        series_labels, series_values = _build_series(records, start, end, agg)
        monthly_labels, monthly_values = _monthly_series(db, item['item_id'], 12)

        if is_discrete_unit(item['unit']):
            total_qty = round(total_qty)
            series_values = [int(round(v)) for v in series_values]
            monthly_values = [int(round(v)) for v in monthly_values]

        analysis = {
            'item': item,
            'days': days,
            'agg': agg,
            'start': start.strftime('%Y-%m-%d'),
            'end': end.strftime('%Y-%m-%d'),
            'current_stock': 0 if item['is_deleted'] else inv.calculate_stock(item['item_id']),
            'total_qty': round(total_qty, 3),
            'record_count': record_count,
            'last_used': last_used,
            'daily_avg': round(total_qty / days, 4),
            'weekly_avg': round(total_qty / (days / 7.0), 4),
            'monthly_avg': round(total_qty / (days / 30.44), 4),
            'prev_total': round(prev_total, 3),
            'change_text': change_text,
            'change_class': change_class,
            'series_labels': series_labels,
            'series_values': series_values,
            'records': records[:200],
            'is_daily_category': is_daily,
        }

    # 历史分类活跃度使用流水快照，已删除物品仍计入历史。
    category_overview = db.query(
        """SELECT COALESCE(NULLIF(u.item_category, ''), i.category, '未分类') AS category,
                  COUNT(*) AS cnt,
                  COUNT(DISTINCT COALESCE(NULLIF(u.original_item_id, ''), u.item_id, '')) AS item_count
           FROM usage_records u
           LEFT JOIN items i ON u.item_id = i.item_id
           WHERE date(u.used_at) >= date('now', '-30 days')
           GROUP BY COALESCE(NULLIF(u.item_category, ''), i.category, '未分类')
           ORDER BY cnt DESC"""
    )

    return render_template('analysis/index.html',
                           items=items,
                           analysis=analysis,
                           monthly_labels=monthly_labels,
                           monthly_values=monthly_values,
                           category_overview=category_overview,
                           range_options=RANGE_OPTIONS,
                           agg_options=AGG_OPTIONS)


@analysis_bp.route('/api/trend')
def api_trend():
    """消耗趋势API（按日）"""
    db = Database(MAIN_DB)
    item_id = request.args.get('item_id', '')
    days = int(request.args.get('days', 30))
    start = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')

    if item_id:
        rows = db.query(
            """SELECT date(used_at) as day, SUM(quantity) as total
               FROM usage_records WHERE original_item_id = ? AND date(used_at) >= date(?)
               GROUP BY date(used_at) ORDER BY day""",
            (item_id, start)
        )
    else:
        rows = db.query(
            """SELECT date(used_at) as day, COUNT(*) as total
               FROM usage_records WHERE date(used_at) >= date(?)
               GROUP BY date(used_at) ORDER BY day""",
            (start,)
        )

    return jsonify(rows)
