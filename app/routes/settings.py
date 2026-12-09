"""系统设置路由"""
from flask import Blueprint, render_template, request, jsonify, send_file
import os
import shutil
from datetime import datetime
from app.db import Database
from config import MAIN_DB, DATA_DIR

settings_bp = Blueprint('settings', __name__)


@settings_bp.route('/')
def index():
    db = Database(MAIN_DB)
    from load_demo_data import check_demo_status
    status = check_demo_status()

    db_size = os.path.getsize(MAIN_DB) if os.path.exists(MAIN_DB) else 0
    db_size_mb = round(db_size / 1024 / 1024, 2)

    backups = []
    backup_dir = os.path.join(DATA_DIR, 'backups')
    if os.path.exists(backup_dir):
        for f in sorted(os.listdir(backup_dir), reverse=True)[:10]:
            fp = os.path.join(backup_dir, f)
            backups.append({
                'name': f,
                'size_mb': round(os.path.getsize(fp) / 1024 / 1024, 2),
                'mtime': datetime.fromtimestamp(os.path.getmtime(fp)).strftime('%Y-%m-%d %H:%M:%S')
            })

    return render_template('settings/index.html',
                           demo_status=status,
                           db_size_mb=db_size_mb,
                           backups=backups)


@settings_bp.route('/backup', methods=['POST'])
def backup_db():
    """备份数据库"""
    db = Database(MAIN_DB)
    backup_dir = os.path.join(DATA_DIR, 'backups')
    os.makedirs(backup_dir, exist_ok=True)

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_path = os.path.join(backup_dir, f'family_stock_{timestamp}.db')

    db.backup(backup_path)
    return jsonify({'success': True, 'message': f'备份成功: {backup_path}'})


@settings_bp.route('/backup/download/<filename>')
def download_backup(filename):
    backup_dir = os.path.join(DATA_DIR, 'backups')
    fp = os.path.join(backup_dir, filename)
    if os.path.exists(fp):
        return send_file(fp, as_attachment=True)
    return jsonify({'success': False, 'message': '文件不存在'}), 404


@settings_bp.route('/backup/delete/<filename>', methods=['POST'])
def delete_backup(filename):
    backup_dir = os.path.join(DATA_DIR, 'backups')
    fp = os.path.join(backup_dir, filename)
    if os.path.exists(fp):
        os.unlink(fp)
        return jsonify({'success': True})
    return jsonify({'success': False})


@settings_bp.route('/restore', methods=['POST'])
def restore_db():
    """从备份恢复"""
    filename = request.form.get('filename')
    if not filename:
        return jsonify({'success': False, 'message': '请选择备份文件'})

    backup_dir = os.path.join(DATA_DIR, 'backups')
    fp = os.path.join(backup_dir, filename)
    if not os.path.exists(fp):
        return jsonify({'success': False, 'message': '备份文件不存在'})

    db = Database(MAIN_DB)
    db.restore(fp)
    return jsonify({'success': True, 'message': '恢复成功，请重启应用'})
