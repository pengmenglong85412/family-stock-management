"""消耗趋势估算路由（不含补货建议）"""
from flask import Blueprint, render_template, request
from app.db import Database
from config import MAIN_DB
from app.services.inventory import InventoryService, PredictionService, is_discrete_unit

prediction_bp = Blueprint('prediction', __name__)


@prediction_bp.route('/')
def index():
    db = Database(MAIN_DB)
    inv = InventoryService(db)
    pred = PredictionService(db)

    try:
        window = int(request.args.get('window', 0))
    except (TypeError, ValueError):
        window = 0
    if window not in (7, 30, 90, 180, 365):
        window = 0

    rows = []
    for item in inv.get_all_stock():
        # 食品默认看短期，日用品等低频物品默认看更长周期
        used_window = window or (30 if item['category'] == '食品' else 90)
        forecast = pred.predict_weighted(item['item_id'], used_window)
        if forecast['data_days'] <= 0:
            continue
        exhaustion = pred.get_exhaustion(item['item_id'], item['current_stock'])
        rows.append({
            'item_id': item['item_id'],
            'name': item['name'],
            'category': item['category'],
            'unit': item['unit'],
            'current_stock': item['current_stock'],
            'daily_avg': forecast['daily_avg'],
            'data_days': forecast['data_days'],
            'window': used_window,
            'reliable': forecast['reliable'],
            'msg': forecast['msg'],
            'exhaustion': exhaustion,
            'anomaly': pred.detect_anomaly(item['item_id']),
        })

    rows.sort(key=lambda x: (
        x['exhaustion']['days_left'] if x.get('exhaustion') else 999999
    ))

    estimated_count = sum(1 for r in rows if r['daily_avg'] > 0)
    reliable_count = sum(1 for r in rows if r['reliable'])
    low_data = sum(1 for r in rows if not r['reliable'])

    return render_template('prediction/index.html',
                           rows=rows,
                           selected_window=window,
                           estimated_count=estimated_count,
                           reliable_count=reliable_count,
                           low_data=low_data)


@prediction_bp.route('/detail/<item_id>')
def detail(item_id):
    db = Database(MAIN_DB)
    inv = InventoryService(db)
    pred = PredictionService(db)

    item = db.query_one("SELECT * FROM items WHERE item_id=?", (item_id,))
    if not item:
        from flask import redirect, url_for
        return redirect(url_for('prediction.index'))

    current = inv.calculate_stock(item_id)

    is_daily = item.get('category') == '食品'
    windows = [7, 30, 60, 90, 180] if is_daily else [7, 30, 90, 180, 365]
    window_predictions = {}
    for w in windows:
        window_predictions[w] = pred.predict_weighted(item_id, w)

    default_window = 30 if is_daily else 90
    exhaustion = pred.get_exhaustion(item_id, current) if current > 0 else None
    anomaly = pred.detect_anomaly(item_id)

    history = pred.get_daily_consumption(item_id, max(90, default_window))
    discrete = is_discrete_unit(item['unit'])
    history_list = [
        {'date': k, 'qty': (int(round(v)) if discrete else v)}
        for k, v in sorted(history.items())
    ]

    return render_template('prediction/detail.html',
                           item=item, current_stock=current,
                           window_predictions=window_predictions,
                           default_window=default_window,
                           exhaustion=exhaustion,
                           anomaly=anomaly,
                           history=history_list)
