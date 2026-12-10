"""数据导入中心路由"""
from flask import Blueprint, render_template, request, jsonify, redirect, url_for, Response
import os
import io
import csv
import tempfile
from datetime import datetime
from app.db import Database
from config import MAIN_DB
from app.services.inventory import parse_quantity
from app.services.item_lifecycle import ItemLifecycleService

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


def _active_import_item(conn, item_id):
    item = conn.execute(
        "SELECT item_id, name, unit, is_active FROM items WHERE item_id = ?", (item_id,)
    ).fetchone()
    if not item:
        raise ValueError('物品 %s 不存在' % item_id)
    if not item['is_active']:
        raise ValueError('物品 %s 已停用，不能导入新库存记录' % item_id)
    return item


def import_to_table(db, import_type, records):
    """将数据导入对应表，库存数量与当前启用物品使用统一校验规则。"""
    if import_type not in EXPORT_CONFIG:
        return {'success': False, 'imported': 0, 'errors': ['未知的导入类型: %s' % import_type]}
    success = 0
    errors = []

    with db.get_conn() as conn:
        for line_no, row in enumerate(records, start=2):
            try:
                if import_type == 'items':
                    item_id = str(row.get('item_id', '') or '').strip()
                    current = conn.execute(
                        "SELECT 1 FROM items WHERE item_id = ?", (item_id,)
                    ).fetchone()
                    if not current:
                        for table in ItemLifecycleService.HISTORY_TABLES:
                            historical = conn.execute(
                                "SELECT 1 FROM %s WHERE original_item_id = ? LIMIT 1" % table,
                                (item_id,),
                            ).fetchone()
                            if historical:
                                raise ValueError('编号 %s 属于已删除历史物品，不能复用' % item_id)
                    cursor = conn.execute("""
                        INSERT OR IGNORE INTO items (item_id, name, category, unit, storage_note, is_active, is_demo_data)
                        VALUES (?,?,?,?,?,1,0)
                    """, (item_id, row.get('name', ''), row.get('category', '食品'),
                          row.get('unit', '个'), row.get('storage_note', '')))
                    success += cursor.rowcount
                    continue

                item_id = str(row.get('item_id', '') or '').strip()
                item = _active_import_item(conn, item_id)
                unit = str(row.get('unit', '') or item['unit']).strip()
                if unit != item['unit']:
                    raise ValueError('导入单位「%s」与物品单位「%s」不一致' % (unit, item['unit']))
                qty, error = parse_quantity(row.get('quantity'), item['unit'])
                if error:
                    raise ValueError(error)

                if import_type == 'purchases':
                    cursor = conn.execute("""
                        INSERT OR IGNORE INTO purchase_batches
                        (purchase_id, item_id, item_name, purchase_date, quantity, unit, batch_note, is_demo_data)
                        VALUES (?,?,?,?,?,?,?,0)
                    """, (row.get('purchase_id', ''), item_id, item['name'],
                          row.get('purchase_date', ''), qty, item['unit'], row.get('batch_note', '')))
                else:
                    cursor = conn.execute("""
                        INSERT OR IGNORE INTO usage_records
                        (usage_id, item_id, item_name, used_at, quantity, unit, usage_type, note, is_demo_data)
                        VALUES (?,?,?,?,?,?,?,?,0)
                    """, (row.get('usage_id', ''), item_id, item['name'], row.get('used_at', ''),
                          qty, item['unit'], row.get('usage_type', '日常领用'), row.get('note', '')))
                success += cursor.rowcount
            except Exception as e:
                errors.append('行 %d: %s' % (line_no, e))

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
