"""数据导入中心路由"""
from flask import Blueprint, render_template, request, jsonify, redirect, url_for, Response
import os
import io
import csv
import tempfile
from datetime import datetime
from app.db import Database
from config import MAIN_DB

import_bp = Blueprint('import', __name__)

EXPORT_CONFIG = {
    'items': {
        'label': '物品基础信息',
        'sql': """SELECT item_id, name, category, unit, specification, storage_note, alias, is_active
                  FROM items ORDER BY item_id""",
        'headers': ['item_id', 'name', 'category', 'unit', 'specification', 'storage_note', 'alias', 'is_active'],
    },
    'purchases': {
        'label': '购买批次',
        'sql': """SELECT purchase_id, item_id, item_name, purchase_date, quantity, unit,
                         production_date, expiry_date, batch_note
                  FROM purchase_batches ORDER BY purchase_date DESC""",
        'headers': ['purchase_id', 'item_id', 'item_name', 'purchase_date', 'quantity', 'unit',
                    'production_date', 'expiry_date', 'batch_note'],
    },
    'usage': {
        'label': '领用记录',
        'sql': """SELECT usage_id, item_id, item_name, used_at, quantity, unit, usage_type, note
                  FROM usage_records ORDER BY used_at DESC""",
        'headers': ['usage_id', 'item_id', 'item_name', 'used_at', 'quantity', 'unit', 'usage_type', 'note'],
    },
}


@import_bp.route('/')
def index():
    db = Database(MAIN_DB)
    from load_demo_data import check_demo_status
    status = check_demo_status()
    return render_template('import_center/index.html', demo_status=status)


@import_bp.route('/demo/load', methods=['POST'])
def load_demo():
    from load_demo_data import load_demo_data, reset_demo_data
    action = request.form.get('action', 'load')

    if action == 'reset':
        ok, msg = reset_demo_data()
    else:
        ok, msg = load_demo_data()

    return jsonify({'success': ok, 'message': msg})


@import_bp.route('/demo/status')
def demo_status():
    from load_demo_data import check_demo_status
    return jsonify(check_demo_status())


@import_bp.route('/file', methods=['GET', 'POST'])
def file_import():
    if request.method == 'POST':
        file = request.files.get('file')
        import_type = request.form.get('import_type', 'items')

        if not file:
            return jsonify({'success': False, 'message': '请选择文件'})

        filename = file.filename.lower()
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.csv')
        file.save(tmp.name)
        tmp.close()

        try:
            if filename.endswith('.xlsx') or filename.endswith('.xls'):
                # 需要 openpyxl
                import pandas as pd
                df = pd.read_excel(tmp.name)
                records = df.to_dict('records')
            elif filename.endswith('.csv'):
                with open(tmp.name, 'r', encoding='utf-8-sig') as f:
                    reader = csv.DictReader(f)
                    records = list(reader)
            else:
                return jsonify({'success': False, 'message': '仅支持 CSV / XLSX 格式'})

            # 导入到对应表
            db = Database(MAIN_DB)
            result = import_to_table(db, import_type, records)
            return jsonify(result)

        except Exception as e:
            return jsonify({'success': False, 'message': f'导入失败: {str(e)}'})
        finally:
            os.unlink(tmp.name)

    return render_template('import_center/file.html')


def import_to_table(db, import_type, records):
    """将数据导入对应表"""
    success = 0
    errors = []

    with db.get_conn() as conn:
        for row in records:
            try:
                if import_type == 'items':
                    conn.execute("""
                        INSERT OR IGNORE INTO items (item_id, name, category, unit, storage_note, is_active, is_demo_data)
                        VALUES (?,?,?,?,?,1,0)
                    """, (row.get('item_id', ''), row.get('name', ''), row.get('category', '食品'),
                          row.get('unit', '个'), row.get('storage_note', '')))
                elif import_type == 'purchases':
                    qty = float(row.get('quantity', 0) or 0)
                    conn.execute("""
                        INSERT OR IGNORE INTO purchase_batches
                        (purchase_id, item_id, item_name, purchase_date, quantity, unit, batch_note, is_demo_data)
                        VALUES (?,?,?,?,?,?,?,0)
                    """, (row.get('purchase_id', ''), row.get('item_id', ''), row.get('item_name', ''),
                          row.get('purchase_date', ''), qty, row.get('unit', '个'),
                          row.get('batch_note', '')))
                elif import_type == 'usage':
                    conn.execute("""
                        INSERT OR IGNORE INTO usage_records
                        (usage_id, item_id, item_name, used_at, quantity, unit, usage_type, note, is_demo_data)
                        VALUES (?,?,?,?,?,?,?,?,0)
                    """, (row.get('usage_id', ''), row.get('item_id', ''), row.get('item_name', ''),
                          row.get('used_at', ''), float(row.get('quantity', 0) or 0),
                          row.get('unit', '个'), row.get('usage_type', '日常领用'), row.get('note', '')))
                else:
                    errors.append(f'未知的导入类型: {import_type}')
                    break
                success += 1
            except Exception as e:
                errors.append(f"行 {success+1}: {str(e)}")

    return {'success': len(errors) == 0, 'imported': success, 'errors': errors[:20]}


@import_bp.route('/export/<export_type>')
def export_csv(export_type):
    """导出 CSV（UTF-8 BOM，便于 Excel 打开）"""
    config = EXPORT_CONFIG.get(export_type)
    if not config:
        return jsonify({'success': False, 'message': '不支持的导出类型'}), 404

    db = Database(MAIN_DB)
    rows = db.query(config['sql'])

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(config['headers'])
    for row in rows:
        writer.writerow([row.get(h, '') for h in config['headers']])

    data = '\ufeff' + buf.getvalue()
    filename = '%s_%s.csv' % (export_type, datetime.now().strftime('%Y%m%d'))
    return Response(
        data, mimetype='text/csv; charset=utf-8',
        headers={'Content-Disposition': 'attachment; filename=%s' % filename}
    )


@import_bp.route('/quality')
def data_quality():
    """数据质量分析"""
    db = Database(MAIN_DB)
    from app.services.inventory import DataQualityService
    dq = DataQualityService(db)
    result = dq.run_checks()

    # 统计各表记录数
    tables = ['items', 'opening_inventories', 'purchase_batches', 'usage_records',
              'return_records', 'recipes', 'recipe_ingredients', 'meal_plans']
    table_counts = {}
    for t in tables:
        try:
            row = db.query_one(f"SELECT COUNT(*) as cnt FROM {t}")
            table_counts[t] = row['cnt']
        except:
            table_counts[t] = 0

    return render_template('import_center/quality.html',
                           quality=result, table_counts=table_counts)
