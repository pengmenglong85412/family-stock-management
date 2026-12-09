"""项目配置"""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 数据目录：本地默认项目下 data/，部署时可通过 DATA_DIR 指向持久磁盘
DATA_DIR = os.environ.get('DATA_DIR') or os.path.join(BASE_DIR, 'data')
DEMO_DIR = os.environ.get('DEMO_DIR') or os.path.join(BASE_DIR, 'data', 'demo')

# 数据库路径 - 主数据库和演示数据库分开，支持 DATABASE_PATH 覆盖
MAIN_DB = os.environ.get('DATABASE_PATH') or os.path.join(DATA_DIR, 'family_stock.db')
DEMO_DB = os.path.join(DATA_DIR, 'family_stock_demo.db')

# Flask配置
SECRET_KEY = os.environ.get('SECRET_KEY') or 'family-stock-management-secret-key'
DEBUG = os.environ.get('FLASK_DEBUG', '0') == '1'
HOST = os.environ.get('HOST', '127.0.0.1')
PORT = int(os.environ.get('PORT', 5000))

# 数据显示
PAGE_SIZE = 20
DATE_FORMAT = '%Y-%m-%d'
DATETIME_FORMAT = '%Y-%m-%d %H:%M:%S'

# 预测参数
PREDICTION_WINDOWS = [7, 30, 60, 90]
DEFAULT_WINDOW = 30
DETECT_ANOMALY_RATIO = 0.5  # 近期消耗高于历史50%时提示异常
