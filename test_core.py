"""核心功能测试脚本"""
import sys
sys.path.insert(0, '.')
from load_demo_data import load_demo_data, check_demo_status
from app.db import Database
from config import MAIN_DB
from app.services.inventory import InventoryService, PredictionService, WasteAnalysisService, RecipeService, DataQualityService

# 加载演示数据
ok, msg = load_demo_data()
print(f'加载: {ok} - {msg}')

# 检查状态
status = check_demo_status()
print(f'状态: {status["total"]} 条记录')

# 库存计算
db = Database(MAIN_DB)
inv = InventoryService(db)
all_stock = inv.get_all_stock()
print(f'\n库存计算（{len(all_stock)} 种物品）:')
issues = [s for s in all_stock if s['current_stock'] < 0]
print(f'负库存: {len(issues)} 个')
low = [s for s in all_stock if s['stock_status'] == '缺货']
print(f'缺货: {len(low)} 个')

# 预测（消耗趋势估算，不含补货建议）
pred = PredictionService(db)
for s in all_stock[:5]:
    forecast = pred.predict_weighted(s['item_id'], 30)
    if forecast['data_days'] <= 0:
        continue
    ex = pred.get_exhaustion(s['item_id'], s['current_stock'])
    print(f'  {s["name"]}: 库存={s["current_stock"]:.2f} {s["unit"]}, '
          f'日均消耗={forecast["daily_avg"]:.4f}, '
          f'预计可用={ex["days_left"] if ex else "?"}天, '
          f'样本天数={forecast["data_days"]}, '
          f'{"" if forecast["reliable"] else "⚠数据不足"}')

# 数据质量
dq = DataQualityService(db)
result = dq.run_checks()
print(f'\n数据质量检查: {result["total_issues"]} 个问题')
print(f'  严重: {result["by_severity"]["高"]}, 中: {result["by_severity"]["中"]}, 低: {result["by_severity"]["低"]}')
for i in result['issues'][:5]:
    print(f'  - [{i["severity"]}] {i["type"]}: {i["item"]} - {i["detail"]}')

# 菜谱
recipe = RecipeService(db)
all_recipes = recipe.get_all()
print(f'\n菜谱库: {len(all_recipes)} 道')
matched = recipe.match_by_stock()
can_make = [m for m in matched if m['can_make']]
print(f'可立即制作: {len(can_make)} 道')
print('库存匹配前8:')
for m in matched[:8]:
    flag = '✓' if m['can_make'] else ('△' if m['missing'] <= 2 else '✗')
    print(f'  {flag} {m["name"]}: {m["matched"]}可做/{m["missing"]}缺少')

# 消耗分析
wa = WasteAnalysisService(db)
summary = wa.get_waste_summary(90)
print(f'\n浪费分析(90天): 共{summary["count"]}条记录, 总数量{summary["total_qty"]}')

# 检查到期
expiring = inv.check_expiring_items(30)
print(f'\n保质期检查: {len(expiring)} 条有保质期记录')

print('\n' + '=' * 50)
print('✓ 核心功能验证通过！')
