"""生产环境 WSGI 入口，避免根目录 app.py 与 app/ 包同名冲突。"""
import runpy
from pathlib import Path

_module = runpy.run_path(str(Path(__file__).with_name('app.py')))
app = _module['app']
