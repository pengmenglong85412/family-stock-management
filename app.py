"""Flask应用主入口"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, render_template, request, jsonify, redirect, url_for
import sqlite3

from config import SECRET_KEY, DEBUG, HOST, PORT, MAIN_DB, DATA_DIR
from app.db import Database

# 确保数据目录存在
os.makedirs(DATA_DIR, exist_ok=True)

# 初始化主数据库
db = Database(MAIN_DB)


def create_app():
    """创建Flask应用"""
    app = Flask(__name__)
    app.secret_key = SECRET_KEY
    app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB

    # 注册路由蓝图
    from app.routes.main import main_bp
    from app.routes.items import items_bp
    from app.routes.inventory import inventory_bp
    from app.routes.purchases import purchases_bp
    from app.routes.usage import usage_bp
    from app.routes.analysis import analysis_bp
    from app.routes.prediction import prediction_bp
    from app.routes.waste import waste_bp
    from app.routes.recipes import recipes_bp
    from app.routes.mealplan import mealplan_bp
    from app.routes.import_center import import_bp
    from app.routes.settings import settings_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(items_bp, url_prefix='/items')
    app.register_blueprint(inventory_bp, url_prefix='/inventory')
    app.register_blueprint(purchases_bp, url_prefix='/purchases')
    app.register_blueprint(usage_bp, url_prefix='/usage')
    app.register_blueprint(analysis_bp, url_prefix='/analysis')
    app.register_blueprint(prediction_bp, url_prefix='/prediction')
    app.register_blueprint(waste_bp, url_prefix='/waste')
    app.register_blueprint(recipes_bp, url_prefix='/recipes')
    app.register_blueprint(mealplan_bp, url_prefix='/mealplan')
    app.register_blueprint(import_bp, url_prefix='/import')
    app.register_blueprint(settings_bp, url_prefix='/settings')

    # 全局模板变量
    @app.context_processor
    def inject_globals():
        return {
            'project_name': '家庭物资智能管理系统',
            'current_year': 2026
        }

    # 数量显示：离散单位取整，连续单位保留小数
    from app.services.inventory import is_discrete_unit

    def _format_qty(value, unit):
        try:
            number = float(value)
        except (TypeError, ValueError):
            return value
        if is_discrete_unit(unit):
            return str(int(round(number)))
        text = '%.2f' % number
        return text.rstrip('0').rstrip('.')

    app.jinja_env.filters['qty'] = _format_qty
    app.jinja_env.globals['is_discrete_unit'] = is_discrete_unit

    # 错误处理
    @app.errorhandler(404)
    def handle_404(e):
        return render_template('error.html', error_code=404, error_message='页面未找到'), 404

    @app.errorhandler(500)
    def handle_500(e):
        return render_template('error.html', error_code=500, error_message='服务器内部错误'), 500

    return app


# 供 gunicorn / WSGI 使用：gunicorn app:app
app = create_app()


if __name__ == '__main__':
    app = create_app()
    print(f"""
╔══════════════════════════════════════════════════════════════╗
║          家庭物资智能管理与消耗预测系统                        ║
╠══════════════════════════════════════════════════════════════╣
║  启动成功！请在浏览器访问:                                    ║
║  http://{HOST}:{str(PORT):<51}║
╠══════════════════════════════════════════════════════════════╣
║  提示：首次使用可进入"系统设置"加载演示数据                    ║
╚══════════════════════════════════════════════════════════════╝
    """)
    app.run(host=HOST, port=PORT, debug=DEBUG)
