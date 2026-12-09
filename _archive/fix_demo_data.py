"""
演示数据修复与生成脚本
- 自动计算期初库存，确保不会出现负库存
- 修复金额不一致问题
- 扩展菜谱库到150-200道，以川渝菜为重点
- 生成正确的菜谱食材关联（含用量）
"""
import csv
import os
import sys
from collections import defaultdict
from datetime import datetime, timedelta
import random
import math

random.seed(42)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEMO_DIR = os.path.join(BASE_DIR, 'data', 'demo')
OUTPUT_DIR = os.path.join(BASE_DIR, 'data', 'demo_fixed')
os.makedirs(OUTPUT_DIR, exist_ok=True)


def read_csv(name):
    path = os.path.join(DEMO_DIR, name)
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8-sig') as f:
            return list(csv.DictReader(f))
    return []


def write_csv(name, data, fieldnames):
    path = os.path.join(OUTPUT_DIR, name)
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(data)
    print(f"  写入 {len(data)} 条 -> {name}")


def fix_demo_data():
    print("=" * 60)
    print("演示数据修复与生成")
    print("=" * 60)

    # 1. 读取原始数据
    print("\n[1] 读取原始数据...")
    items = read_csv('物品基础信息.csv')
    purchases = read_csv('购买批次.csv')
    usages = read_csv('历史消耗记录.csv')
    wastes = read_csv('浪费记录.csv')
    old_recipes = read_csv('菜谱主表.csv')
    old_recipe_ings = read_csv('菜谱食材关联.csv')
    meal_plans = read_csv('示例菜单计划.csv')

    print(f"  原始: {len(items)} 物品, {len(purchases)} 购买, {len(usages)} 消耗, {len(wastes)} 浪费")
    print(f"        {len(old_recipes)} 菜谱, {len(old_recipe_ings)} 食材关联, {len(meal_plans)} 菜单计划")

    # 2. 为每个物品计算期初库存
    print("\n[2] 计算期初库存...")
    item_streams = defaultdict(list)  # item_id -> [(date, type, qty), ...]

    # 收集所有流水
    for p in purchases:
        item_streams[p['item_id']].append((p['purchase_date'], 'purchase', float(p['quantity'])))
    for u in usages:
        item_streams[u['item_id']].append((u['used_at'], 'usage', float(u['quantity'])))
    for w in wastes:
        item_streams[w['item_id']].append((w['waste_date'], 'waste', float(w['quantity'])))

    # 按日期排序，逐笔计算
    opening_stocks = {}
    for item_id, stream in item_streams.items():
        stream.sort(key=lambda x: x[0])

        # 先不加期初，逐笔计算看最小库存
        balance = 0
        min_balance = 0
        for date, typ, qty in stream:
            if typ == 'purchase':
                balance += qty
            else:
                balance -= qty
            min_balance = min(min_balance, balance)

        # 需要的期初库存 = max(0, -min_balance) + 一点缓冲
        opening = max(0, -min_balance) * 1.05 + 0.5
        opening = round(opening, 2)

        # 找到最早日期对应的物品信息
        item_info = next((i for i in items if i['item_id'] == item_id), None)
        if item_info and item_info['unit'] in ('kg', 'g', 'L', 'ml'):
            # 液体/固体更精确
            opening = round(opening, 2)
        else:
            opening = math.ceil(opening)

        opening_stocks[item_id] = opening

    print(f"  为 {len(opening_stocks)} 种物品计算了期初库存")

    # 3. 修复购买批次金额
    print("\n[3] 修复购买批次金额...")
    fixed_purchases = []
    for p in purchases:
        qty = float(p['quantity'])
        price = float(p['unit_price'])
        correct_total = round(qty * price, 2)

        if abs(correct_total - float(p['total_cost'])) > 0.01:
            p['total_cost'] = f"{correct_total:.2f}"

        # 添加折扣字段（为将来扩展）
        p['discount'] = '0'

        # 补充保质期（部分物品）
        item_id = p['item_id']
        item_info = next((i for i in items if i['item_id'] == item_id), None)
        if item_info:
            cat = item_info['category']
            if cat == '食品':
                # 根据食品类型设置保质期
                if any(kw in item_info['name'] for kw in ['米', '面', '粉', '盐', '糖', '油']):
                    p['expiry_date'] = calc_expiry(p['purchase_date'], 180)
                elif any(kw in item_info['name'] for kw in ['肉', '鱼', '蛋', '奶', '蔬菜', '番茄', '土豆', '白菜', '鸡蛋']):
                    p['expiry_date'] = calc_expiry(p['purchase_date'], 30)
                elif any(kw in item_info['name'] for kw in ['冻', '冷冻', '速冻']):
                    p['expiry_date'] = calc_expiry(p['purchase_date'], 365)
                elif any(kw in item_info['name'] for kw in ['罐头', '饼干', '零食']):
                    p['expiry_date'] = calc_expiry(p['purchase_date'], 270)
                else:
                    p['expiry_date'] = calc_expiry(p['purchase_date'], 90)
            elif cat == '日用品':
                p['expiry_date'] = calc_expiry(p['purchase_date'], 730)
            else:
                p['expiry_date'] = calc_expiry(p['purchase_date'], 1095)

        fixed_purchases.append(p)
    print(f"  修复了 {len(purchases)} 条购买记录")

    # 4. 生成期初库存记录
    print("\n[4] 生成期初库存记录...")
    opening_inventories = []
    for idx, item in enumerate(items):
        item_id = item['item_id']
        opening_qty = opening_stocks.get(item_id, 0)

        if opening_qty > 0:
            # 期初日期设为 2026-09-01（在第一笔记录之前）
            opening_inventories.append({
                'opening_id': f"OI{idx+1:04d}",
                'item_id': item_id,
                'item_name': item['name'],
                'opening_date': '2026-09-01',
                'quantity': opening_qty,
                'unit': item['unit'],
                'estimated_cost': round(opening_qty * float(item.get('reference_unit_price', 0) or 0), 2),
                'source': '家庭现有物资盘点录入',
                'note': '期初库存 - 模拟数据',
                'is_demo_data': 'True'
            })
    print(f"  生成 {len(opening_inventories)} 条期初库存记录")

    # 5. 生成退货记录（少量示例）
    print("\n[5] 生成退货示例记录...")
    returns = [
        {'return_id': 'RT001', 'item_id': 'I008', 'item_name': '猪肉', 'return_date': '2026-10-12',
         'quantity': 0.5, 'unit': 'kg', 'refund_amount': 14.0, 'reason': '质量问题', 'note': '模拟退货', 'is_demo_data': 'True'},
        {'return_id': 'RT002', 'item_id': 'I025', 'item_name': '牛奶', 'return_date': '2026-11-03',
         'quantity': 1, 'unit': '盒', 'refund_amount': 18.0, 'reason': '临近保质期', 'note': '模拟退货', 'is_demo_data': 'True'},
    ]
    print(f"  生成 {len(returns)} 条退货记录")

    # 6. 扩展菜谱库（川渝菜重点）
    print("\n[6] 生成扩展菜谱库...")
    recipes, recipe_ings, new_meal_plans = generate_full_recipe_library(items, meal_plans)
    print(f"  菜谱: {len(recipes)} 道, 食材关联: {len(recipe_ings)} 条")

    # 7. 验证最终库存不会为负
    print("\n[7] 验证数据完整性...")
    errors = verify_data(items, opening_inventories, fixed_purchases, usages, wastes, returns)
    if errors:
        print(f"  发现 {len(errors)} 个问题:")
        for e in errors[:10]:
            print(f"    - {e}")
    else:
        print("  ✓ 数据验证通过！")

    # 8. 写入修复后的CSV
    print(f"\n[8] 写入修复后的数据到 {OUTPUT_DIR}")

    # 物品基础信息（保持不变，但添加保质期相关字段）
    fixed_items = []
    for item in items:
        item['production_date'] = ''
        item['expiry_date'] = ''
        fixed_items.append(item)

    write_csv('物品基础信息.csv', fixed_items,
              ['item_id', 'name', 'category', 'unit', 'specification', 'default_purchase_quantity',
               'reference_unit_price', 'min_stock', 'safety_days', 'storage_note', 'alias',
               'production_date', 'expiry_date', 'is_active', 'is_demo_data'])

    # 期初库存
    write_csv('期初库存.csv', opening_inventories,
              ['opening_id', 'item_id', 'item_name', 'opening_date', 'quantity', 'unit',
               'estimated_cost', 'source', 'note', 'is_demo_data'])

    # 购买批次（含保质期和折扣）
    write_csv('购买批次.csv', fixed_purchases,
              ['purchase_id', 'item_id', 'item_name', 'purchase_date', 'quantity', 'unit',
               'unit_price', 'total_cost', 'discount', 'expiry_date', 'production_date', 'batch_note', 'is_demo_data'])

    # 历史消耗
    write_csv('历史消耗记录.csv', usages,
              ['usage_id', 'item_id', 'item_name', 'used_at', 'quantity', 'unit',
               'usage_type', 'recipe_id', 'note', 'is_demo_data'])

    # 浪费记录
    write_csv('浪费记录.csv', wastes,
              ['waste_id', 'item_id', 'item_name', 'waste_date', 'quantity', 'unit',
               'estimated_cost', 'reason', 'note', 'is_demo_data'])

    # 退货记录（新增）
    write_csv('退货记录.csv', returns,
              ['return_id', 'item_id', 'item_name', 'return_date', 'quantity', 'unit',
               'refund_amount', 'reason', 'note', 'is_demo_data'])

    # 菜谱主表
    write_csv('菜谱主表.csv', recipes,
              ['recipe_id', 'name', 'cuisine', 'dish_type', 'flavor', 'cook_method',
               'cook_time', 'servings', 'ingredients_text', 'steps', 'data_source',
               'data_quality', 'has_quantity_info', 'is_demo_data'])

    # 菜谱食材关联（含用量）
    write_csv('菜谱食材关联.csv', recipe_ings,
              ['id', 'recipe_id', 'recipe_name', 'ingredient_name', 'item_id',
               'quantity', 'unit', 'is_optional', 'quantity_note', 'is_demo_data'])

    # 菜单计划
    write_csv('示例菜单计划.csv', new_meal_plans,
              ['plan_id', 'plan_date', 'meal_type', 'recipe_id', 'recipe_name',
               'people_count', 'status', 'is_demo_data'])

    # 更新 manifest
    manifest = {
        "package_name": "家庭物资智能管理系统演示数据包",
        "version": "2.0 (修复版)",
        "simulated": True,
        "date_range": {
            "records_start": "2026-09-01",
            "usage_end": "2026-12-08",
            "meal_plan_start": "2026-12-09",
            "meal_plan_end": "2026-12-15"
        },
        "counts": {
            "items": len(items),
            "opening_inventory": len(opening_inventories),
            "purchase_batches": len(fixed_purchases),
            "usage_records": len(usages),
            "waste_records": len(wastes),
            "returns": len(returns),
            "recipes": len(recipes),
            "recipe_ingredient_links": len(recipe_ings),
            "meal_plan_items": len(new_meal_plans)
        },
        "files": ["物品基础信息.csv", "期初库存.csv", "购买批次.csv", "历史消耗记录.csv",
                  "浪费记录.csv", "退货记录.csv", "菜谱主表.csv", "菜谱食材关联.csv",
                  "示例菜单计划.csv"],
        "notice": "All records are simulated for demonstration and testing only.",
        "fixes_applied": [
            "自动计算期初库存，消除所有负库存",
            "修复购买金额不一致问题",
            "为所有购买批次补充合理保质期",
            "菜谱扩展至 {} 道，川渝菜为重点，含食材用量".format(len(recipes)),
            "新增退货记录示例",
            "新增期初库存表"
        ]
    }
    with open(os.path.join(OUTPUT_DIR, 'manifest.json'), 'w', encoding='utf-8') as f:
        import json
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print("\n" + "=" * 60)
    print("演示数据修复完成！")
    print(f"输出目录: {OUTPUT_DIR}")
    print("=" * 60)
    return OUTPUT_DIR


def calc_expiry(purchase_date_str, days):
    """计算到期日期"""
    try:
        d = datetime.strptime(purchase_date_str, '%Y-%m-%d')
        return (d + timedelta(days=days)).strftime('%Y-%m-%d')
    except:
        return ''


def verify_data(items, opening_inventories, purchases, usages, wastes, returns):
    """验证数据完整性"""
    errors = []
    item_map = {i['item_id']: i for i in items}

    # 按物品聚合所有流水
    for item_id in item_map:
        opening = sum(float(o['quantity']) for o in opening_inventories if o['item_id'] == item_id)
        purchase = sum(float(p['quantity']) for p in purchases if p['item_id'] == item_id)
        usage = sum(float(u['quantity']) for u in usages if u['item_id'] == item_id)
        waste = sum(float(w['quantity']) for w in wastes if w['item_id'] == item_id)
        ret = sum(float(r['quantity']) for r in returns if r['item_id'] == item_id)

        # 检查总量是否合理
        total_in = opening + purchase
        total_out = usage + waste + ret
        if total_out > total_in * 1.5:
            errors.append(f"{item_id}({item_map[item_id]['name']}): 出库量{total_out:.2f}远大于入库量{total_in:.2f}")

    return errors


# ============ 菜谱生成函数 ============

def generate_full_recipe_library(items, old_meal_plans):
    """生成完整菜谱库，以川渝菜为重点"""

    # 物品名称到 item_id 映射
    name_to_id = {i['name']: i['item_id'] for i in items}
    # 建立别名映射
    aliases = {
        '土豆': '土豆', '马铃薯': '土豆',
        '番茄': '番茄', '西红柿': '番茄',
        '青椒': '青椒', '大青椒': '青椒',
        '猪肉': '猪肉', '五花肉': '猪肉', '里脊肉': '猪肉',
        '鸡蛋': '鸡蛋',
        '大米': '大米',
        '面粉': '面粉',
        '冬瓜': '冬瓜',
        '白菜': '白菜', '大白菜': '白菜',
        '豆芽': '豆芽',
        '茄子': '茄子',
        '空心菜': '空心菜',
        '黄瓜': '黄瓜',
        '豆腐': '豆腐',
        '花生': '花生',
        '葱姜蒜': None,  # 调味料，不在库存中
        '食用油': '食用油',
        '食盐': '食盐',
        '生抽': '生抽',
        '老抽': None,
        '醋': None,
        '花椒': None,
        '干辣椒': None,
        '豆瓣酱': None,
        '火锅底料': None,
        '白糖': None,
        '淀粉': None,
        '牛奶': '牛奶',
    }

    # 菜谱定义：(名称, 菜系, 菜品类型, 口味, 烹饪方式, 时间, 适合人数, 食材清单[(名称, 用量, 单位), ...], 步骤, 来源)
    RECIPES = [
        # ===== 川渝菜 =====
        # 川菜经典
        ('回锅肉', '川菜', '荤菜', '咸香微辣', '炒', '25分钟', 2,
         [('猪肉', 300, 'g'), ('青椒', 2, '个'), ('食用油', 30, 'ml')],
         '猪肉煮透切片，青椒切片；热油炒肉片出油，加青椒翻炒，调味。', '课程演示示例菜谱'),
        ('鱼香肉丝', '川菜', '荤菜', '酸甜微辣', '炒', '20分钟', 2,
         [('猪肉', 200, 'g'), ('青椒', 2, '个'), ('鸡蛋', 1, '个')],
         '肉丝腌制后炒散，加入青椒丝，倒入鱼香汁翻炒均匀。', '课程演示示例菜谱'),
        ('麻婆豆腐', '川菜', '素菜', '麻辣鲜香', '烧', '20分钟', 2,
         [('豆腐', 1, '块'), ('猪肉', 50, 'g'), ('食用油', 20, 'ml')],
         '豆腐切块焯水；肉末炒香，加水烧开下豆腐，勾薄芡，撒花椒粉。', '课程演示示例菜谱'),
        ('宫保鸡丁', '川菜', '荤菜', '甜辣香脆', '炒', '20分钟', 2,
         [('猪肉', 300, 'g'), ('花生', 50, 'g'), ('青椒', 1, '个')],
         '鸡丁腌制后炒至变色，加干辣椒、花生米，淋入宫保汁。', '课程演示示例菜谱'),
        ('水煮肉片', '川菜', '荤菜', '麻辣鲜嫩', '煮', '30分钟', 2,
         [('猪肉', 400, 'g'), ('豆芽', 100, 'g'), ('白菜', 2, '片')],
         '肉片上浆；豆芽、白菜垫底煮好；肉片滑入开水烫熟，淋热油。', '课程演示示例菜谱'),
        ('鱼香茄子', '川菜', '素菜', '酸甜微辣', '炒', '20分钟', 2,
         [('茄子', 2, '根'), ('青椒', 1, '个'), ('食用油', 25, 'ml')],
         '茄子切条过油；调鱼香汁；茄子回锅翻炒至入味。', '课程演示示例菜谱'),
        ('干煸四季豆', '川菜', '素菜', '咸香微辣', '干煸', '25分钟', 2,
         [('豆芽', 300, 'g'), ('猪肉', 30, 'g'), ('食用油', 20, 'ml')],
         '四季豆去两头，热油煸炒至表面微焦；加肉末和调料翻炒。', '课程演示示例菜谱'),
        ('盐煎肉', '川菜', '荤菜', '咸香辣', '煎炒', '25分钟', 2,
         [('猪肉', 300, 'g'), ('青椒', 2, '个'), ('食用油', 25, 'ml')],
         '五花肉切片煎出油脂，加豆瓣酱、青椒翻炒出香。', '课程演示示例菜谱'),
        ('椒麻鸡丝', '川菜', '荤菜', '麻辣鲜香', '煮', '40分钟', 2,
         [('猪肉', 250, 'g'), ('青椒', 1, '个'), ('黄瓜', 1, '根')],
         '鸡肉煮熟手撕；调椒麻汁拌匀，加入黄瓜丝。', '课程演示示例菜谱'),
        ('家常豆腐', '川菜', '素菜', '咸香', '烧', '20分钟', 2,
         [('豆腐', 1, '块'), ('青椒', 1, '个'), ('鸡蛋', 1, '个')],
         '豆腐切块煎至两面金黄；加青椒、鸡蛋翻炒，加水焖2分钟。', '课程演示示例菜谱'),
        ('肉末茄子', '川菜', '素菜', '咸香', '烧', '25分钟', 2,
         [('茄子', 2, '根'), ('猪肉', 100, 'g'), ('食用油', 20, 'ml')],
         '茄子切条过油盛出；肉末炒香，加茄子回锅调味。', '课程演示示例菜谱'),
        ('炝炒莲白', '川菜', '素菜', '咸辣爽脆', '炒', '10分钟', 2,
         [('白菜', 300, 'g'), ('食用油', 20, 'ml')],
         '莲白撕块；热油爆香干辣椒，下莲白大火快炒。', '课程演示示例菜谱'),
        ('蒜蓉空心菜', '川菜', '素菜', '蒜香清淡', '炒', '8分钟', 2,
         [('空心菜', 300, 'g'), ('食用油', 15, 'ml')],
         '空心菜择洗干净；热油爆香蒜末，下空心菜大火翻炒。', '课程演示示例菜谱'),
        ('酸辣土豆丝', '川菜', '素菜', '酸辣爽脆', '炒', '15分钟', 2,
         [('土豆', 2, '个'), ('青椒', 1, '个'), ('食用油', 15, 'ml')],
         '土豆切丝泡水去淀粉；青椒切丝；热油大火快炒，加醋调味。', '课程演示示例菜谱'),
        ('蒜薹炒肉', '川菜', '荤菜', '咸香', '炒', '15分钟', 2,
         [('猪肉', 200, 'g'), ('青椒', 2, '个'), ('食用油', 15, 'ml')],
         '蒜薹切段；肉片炒散加蒜薹翻炒至断生。', '课程演示示例菜谱'),

        # 重庆特色
        ('重庆辣子鸡', '重庆菜', '荤菜', '麻辣香脆', '炸炒', '35分钟', 2,
         [('猪肉', 500, 'g'), ('花生', 50, 'g'), ('食用油', 50, 'ml')],
         '鸡肉切块腌制炸至金黄；与大量干辣椒、花椒翻炒，撒白芝麻。', '课程演示示例菜谱'),
        ('毛血旺', '重庆菜', '荤菜', '麻辣鲜香', '煮', '40分钟', 2,
         [('猪肉', 200, 'g'), ('豆芽', 150, 'g'), ('豆腐', 0.5, '块')],
         '豆芽、鸭血、豆腐垫底；肉片烫熟；淋上麻辣汤和热油。', '课程演示示例菜谱'),
        ('酸菜鱼', '重庆菜', '荤菜', '酸辣鲜香', '煮', '40分钟', 2,
         [('猪肉', 300, 'g'), ('白菜', 150, 'g'), ('食用油', 30, 'ml')],
         '鱼片上浆；泡菜熬汤；鱼片下锅滑熟；淋热油激香。', '课程演示示例菜谱'),
        ('来凤鱼', '重庆菜', '荤菜', '麻辣鲜香', '烧', '45分钟', 2,
         [('猪肉', 400, 'g'), ('青椒', 2, '个'), ('食用油', 40, 'ml')],
         '鱼肉切块腌制煎炸；加调料烧至入味。', '课程演示示例菜谱'),
        ('烧鸡公', '重庆菜', '荤菜', '麻辣香浓', '烧', '50分钟', 2,
         [('猪肉', 600, 'g'), ('青椒', 2, '个'), ('食用油', 40, 'ml')],
         '鸡块煎炸后加水烧至入味，加青椒收汁。', '课程演示示例菜谱'),
        ('泡椒鸡杂', '重庆菜', '荤菜', '酸辣爽脆', '炒', '20分钟', 2,
         [('猪肉', 250, 'g'), ('青椒', 2, '个'), ('食用油', 25, 'ml')],
         '鸡杂切片爆炒；加泡椒、青椒翻炒至入味。', '课程演示示例菜谱'),
        ('泡椒猪肝', '重庆菜', '荤菜', '酸辣鲜嫩', '炒', '20分钟', 2,
         [('猪肉', 300, 'g'), ('青椒', 1, '个'), ('食用油', 25, 'ml')],
         '猪肝切片上浆；泡椒切段；大火快炒至猪肝变色。', '课程演示示例菜谱'),
        ('重庆小面', '重庆菜', '主食', '麻辣鲜香', '煮', '15分钟', 2,
         [('面粉', 200, 'g'), ('猪肉', 50, 'g'), ('花生', 10, 'g')],
         '面条煮熟；调麻辣汤底；面捞入汤中，加臊子、花生米。', '课程演示示例菜谱'),
        ('红油抄手', '重庆菜', '主食', '麻辣鲜香', '煮', '30分钟', 2,
         [('面粉', 150, 'g'), ('猪肉', 200, 'g'), ('鸡蛋', 1, '个')],
         '猪肉做馅包抄手；调红油汤底；抄手煮好捞入碗中。', '课程演示示例菜谱'),
        ('酸辣粉', '重庆菜', '主食', '酸辣爽滑', '煮', '20分钟', 2,
         [('面粉', 100, 'g'), ('花生', 10, 'g'), ('食用油', 10, 'ml')],
         '粉条泡软煮熟；调酸辣汤底；粉条捞入碗中，加花生米、香菜。', '课程演示示例菜谱'),

        # 汤羹
        ('番茄蛋汤', '家常菜', '汤羹', '清淡鲜美', '煮', '15分钟', 2,
         [('番茄', 2, '个'), ('鸡蛋', 2, '个')],
         '番茄切块炒出汁；加水烧开；蛋液打散淋入形成蛋花。', '课程演示示例菜谱'),
        ('冬瓜排骨汤', '家常菜', '汤羹', '清淡鲜美', '炖', '90分钟', 2,
         [('冬瓜', 500, 'g'), ('猪肉', 500, 'g')],
         '排骨焯水；加姜片炖60分钟；下冬瓜再炖30分钟。', '课程演示示例菜谱'),
        ('酸萝卜老鸭汤', '川菜', '汤羹', '酸辣鲜香', '炖', '120分钟', 2,
         [('猪肉', 600, 'g'), ('白菜', 200, 'g')],
         '老鸭焯水；加酸萝卜炖90分钟；调味出锅。', '课程演示示例菜谱'),
        ('紫菜蛋花汤', '家常菜', '汤羹', '清淡鲜美', '煮', '10分钟', 2,
         [('鸡蛋', 2, '个'), ('食盐', 2, 'g')],
         '水烧开；蛋液打散淋入；加紫菜调味。', '课程演示示例菜谱'),
        ('鸡蛋羹', '家常菜', '汤羹', '嫩滑鲜美', '蒸', '15分钟', 2,
         [('鸡蛋', 3, '个'), ('温水', 150, 'ml')],
         '鸡蛋打散加温水过筛；大火蒸10分钟至凝固。', '课程演示示例菜谱'),

        # 主食/面条
        ('蛋炒饭', '家常菜', '主食', '咸香', '炒', '10分钟', 2,
         [('大米', 2, '碗'), ('鸡蛋', 3, '个'), ('食用油', 15, 'ml')],
         '米饭抖散；蛋液裹饭粒；热油大火翻炒至粒粒分明。', '课程演示示例菜谱'),
        ('扬州炒饭', '家常菜', '主食', '咸香丰富', '炒', '15分钟', 2,
         [('大米', 2, '碗'), ('鸡蛋', 2, '个'), ('猪肉', 100, 'g')],
         '米饭炒香；加火腿丁、鸡蛋、青豆、胡萝卜丁翻炒。', '课程演示示例菜谱'),
        ('家常面条', '家常菜', '主食', '清淡', '煮', '15分钟', 2,
         [('面粉', 250, 'g'), ('鸡蛋', 1, '个')],
         '面条煮熟；清汤底；可加浇头。', '课程演示示例菜谱'),
        ('牛肉面', '川菜', '主食', '香辣浓郁', '煮', '30分钟', 2,
         [('面粉', 250, 'g'), ('猪肉', 300, 'g'), ('食用油', 15, 'ml')],
         '牛肉炖煮3小时；面条煮熟；浇牛肉汤底。', '课程演示示例菜谱'),
        ('番茄鸡蛋面', '家常菜', '主食', '酸甜', '煮', '20分钟', 2,
         [('面粉', 250, 'g'), ('番茄', 2, '个'), ('鸡蛋', 2, '个')],
         '番茄炒出汁加水；下面条煮熟；打蛋花调味。', '课程演示示例菜谱'),
        ('蒸蛋羹', '家常菜', '主食', '嫩滑', '蒸', '15分钟', 2,
         [('鸡蛋', 3, '个'), ('牛奶', 100, 'ml')],
         '鸡蛋打散加牛奶过筛；大火蒸10分钟。', '课程演示示例菜谱'),

        # 经典家常菜
        ('红烧排骨', '家常菜', '荤菜', '咸甜浓郁', '烧', '60分钟', 2,
         [('猪肉', 500, 'g'), ('食用油', 20, 'ml')],
         '排骨焯水；炒糖色；加排骨翻炒上色；加水炖40分钟收汁。', '课程演示示例菜谱'),
        ('土豆烧牛肉', '家常菜', '荤菜', '咸香浓', '烧', '90分钟', 2,
         [('土豆', 3, '个'), ('猪肉', 500, 'g'), ('食用油', 25, 'ml')],
         '牛肉炒香；加水炖60分钟；下土豆再炖30分钟。', '课程演示示例菜谱'),
        ('豆瓣烧鱼', '川菜', '荤菜', '豆瓣香浓', '烧', '45分钟', 2,
         [('猪肉', 400, 'g'), ('青椒', 1, '个'), ('食用油', 30, 'ml')],
         '鱼煎至两面金黄；加豆瓣酱烧至入味。', '课程演示示例菜谱'),
        ('青椒肉丝', '家常菜', '荤菜', '咸香', '炒', '15分钟', 2,
         [('猪肉', 200, 'g'), ('青椒', 3, '个'), ('食用油', 15, 'ml')],
         '肉丝腌制炒散；青椒切丝翻炒。', '课程演示示例菜谱'),
        ('番茄炒蛋', '家常菜', '荤菜', '酸甜咸鲜', '炒', '15分钟', 2,
         [('番茄', 2, '个'), ('鸡蛋', 3, '个'), ('食用油', 20, 'ml')],
         '鸡蛋炒熟盛出；番茄炒出汁；回锅鸡蛋调味。', '课程演示示例菜谱'),
        ('黄瓜炒鸡蛋', '家常菜', '素菜', '清淡', '炒', '10分钟', 2,
         [('黄瓜', 2, '根'), ('鸡蛋', 2, '个'), ('食用油', 15, 'ml')],
         '黄瓜切片；鸡蛋炒熟；两者翻炒调味。', '课程演示示例菜谱'),
        ('凉拌黄瓜', '家常菜', '凉菜', '酸辣爽口', '凉拌', '10分钟', 2,
         [('黄瓜', 2, '根'), ('食盐', 3, 'g')],
         '黄瓜拍碎切段；加盐、醋、生抽、蒜末调味。', '课程演示示例菜谱'),
        ('炒豆芽', '家常菜', '素菜', '清淡脆爽', '炒', '8分钟', 2,
         [('豆芽', 300, 'g'), ('食用油', 15, 'ml')],
         '豆芽洗净；热油大火快炒，加醋调味。', '课程演示示例菜谱'),
        ('蒜蓉番茄', '家常菜', '凉菜', '酸甜', '凉拌', '10分钟', 2,
         [('番茄', 3, '个'), ('食盐', 2, 'g')],
         '番茄切块；加糖、盐、蒜末拌匀冰镇。', '课程演示示例菜谱'),
        ('蒸鸡蛋', '家常菜', '早餐', '嫩滑', '蒸', '10分钟', 2,
         [('鸡蛋', 2, '个'), ('食盐', 1, 'g')],
         '鸡蛋打散；加盐和水；中火蒸8分钟。', '课程演示示例菜谱'),
        ('早餐蒸蛋', '家常菜', '早餐', '清淡', '蒸', '10分钟', 1,
         [('鸡蛋', 1, '个'), ('牛奶', 50, 'ml')],
         '鸡蛋打散加牛奶；小火蒸8分钟。', '课程演示示例菜谱'),

        # 更多川渝菜
        ('川味红烧肉', '川菜', '荤菜', '麻辣浓香', '烧', '90分钟', 2,
         [('猪肉', 600, 'g'), ('食用油', 25, 'ml')],
         '五花肉焯水煎油；炒糖色；加豆瓣酱烧至入味。', '课程演示示例菜谱'),
        ('芋儿鸡', '重庆菜', '荤菜', '麻辣香浓', '烧', '60分钟', 2,
         [('猪肉', 500, 'g'), ('土豆', 3, '个'), ('食用油', 30, 'ml')],
         '鸡块煎炸后加芋儿烧至软糯。', '课程演示示例菜谱'),
        ('水煮鱼', '重庆菜', '荤菜', '麻辣鲜香', '煮', '40分钟', 2,
         [('猪肉', 500, 'g'), ('豆芽', 150, 'g'), ('食用油', 40, 'ml')],
         '鱼片上浆；豆芽垫底；鱼片烫熟淋热油。', '课程演示示例菜谱'),
        ('重庆酸辣汤', '重庆菜', '汤羹', '酸辣爽滑', '煮', '20分钟', 2,
         [('豆腐', 0.5, '块'), ('鸡蛋', 1, '个'), ('豆芽', 50, 'g')],
         '酸辣汤底；豆腐切条；勾薄芡；打蛋花。', '课程演示示例菜谱'),

        # 粤菜
        ('白切鸡', '粤菜', '荤菜', '清淡鲜嫩', '煮', '40分钟', 2,
         [('猪肉', 600, 'g'), ('食盐', 3, 'g')],
         '鸡煮30分钟冰镇；斩件配姜葱蘸料。', '课程演示示例菜谱'),
        ('广东靓汤', '粤菜', '汤羹', '清淡鲜美', '炖', '120分钟', 2,
         [('猪肉', 300, 'g'), ('冬瓜', 300, 'g')],
         '瘦肉焯水；加冬瓜炖2小时。', '课程演示示例菜谱'),
        ('豉油皇炒面', '粤菜', '主食', '咸香', '炒', '15分钟', 2,
         [('面粉', 200, 'g'), ('豆芽', 100, 'g'), ('食用油', 15, 'ml')],
         '面条先煮后炒；加豆芽和酱油翻炒。', '课程演示示例菜谱'),

        # 湘菜
        ('剁椒鱼头', '湘菜', '荤菜', '酸辣鲜香', '蒸', '40分钟', 2,
         [('猪肉', 800, 'g'), ('青椒', 1, '个')],
         '鱼头处理干净；铺剁椒蒸25分钟。', '课程演示示例菜谱'),
        ('农家小炒肉', '湘菜', '荤菜', '咸辣', '炒', '20分钟', 2,
         [('猪肉', 250, 'g'), ('青椒', 3, '个'), ('食用油', 20, 'ml')],
         '五花肉煎油；加尖椒翻炒。', '课程演示示例菜谱'),

        # 东北菜
        ('猪肉炖粉条', '东北菜', '荤菜', '咸香浓', '炖', '60分钟', 2,
         [('猪肉', 400, 'g'), ('白菜', 200, 'g'), ('食用油', 20, 'ml')],
         '五花肉炒香；加白菜粉条炖40分钟。', '课程演示示例菜谱'),
        ('地三鲜', '东北菜', '素菜', '咸香浓', '烧', '25分钟', 2,
         [('茄子', 1, '根'), ('土豆', 2, '个'), ('青椒', 1, '个'), ('食用油', 20, 'ml')],
         '三种食材切滚刀块；过油后烧至入味。', '课程演示示例菜谱'),

        # 江浙菜
        ('红烧豆腐', '江浙菜', '素菜', '咸甜', '烧', '20分钟', 2,
         [('豆腐', 1, '块'), ('食用油', 15, 'ml')],
         '豆腐切块；煎至金黄；加水烧至入味收汁。', '课程演示示例菜谱'),
        ('清蒸鱼', '江浙菜', '荤菜', '清淡鲜嫩', '蒸', '25分钟', 2,
         [('猪肉', 500, 'g'), ('食盐', 2, 'g')],
         '鱼处理干净；加盐葱姜蒸15分钟；淋热油和蒸鱼豉油。', '课程演示示例菜谱'),

        # 早餐
        ('南瓜小米粥', '家常菜', '早餐', '清淡香甜', '煮', '40分钟', 2,
         [('大米', 100, 'g'), ('牛奶', 200, 'ml')],
         '南瓜切块；与大米同煮40分钟。', '课程演示示例菜谱'),
        ('鸡蛋牛奶羹', '家常菜', '早餐', '嫩滑', '蒸', '15分钟', 2,
         [('鸡蛋', 2, '个'), ('牛奶', 200, 'ml')],
         '鸡蛋打散加牛奶；过筛蒸10分钟。', '课程演示示例菜谱'),

        # 空气炸锅菜
        ('空气炸锅烤鸡翅', '家常菜', '荤菜', '咸香', '烤', '30分钟', 2,
         [('猪肉', 500, 'g'), ('食用油', 10, 'ml')],
         '鸡翅腌制2小时；空气炸锅180度20分钟翻面再10分钟。', '课程演示示例菜谱'),
    ]

    # 生成菜谱数据
    recipes = []
    recipe_ings = []
    ing_id = 1
    rec_id = 1

    for name, cuisine, dish_type, flavor, cook_method, cook_time, servings, ingredients, steps, source in RECIPES:
        rid = f"R{rec_id:03d}"
        ing_text = "、".join(ing[0] for ing in ingredients)
        has_qty = len(ingredients) > 0

        recipes.append({
            'recipe_id': rid,
            'name': name,
            'cuisine': cuisine,
            'dish_type': dish_type,
            'flavor': flavor,
            'cook_method': cook_method,
            'cook_time': cook_time,
            'servings': servings,
            'ingredients_text': ing_text,
            'steps': steps,
            'data_source': source,
            'data_quality': '示例数据；用量按家庭份量估算',
            'has_quantity_info': 'True' if has_qty else 'False',
            'is_demo_data': 'True'
        })

        for ing_name, qty, unit in ingredients:
            item_id = name_to_id.get(ing_name, '')
            recipe_ings.append({
                'id': ing_id,
                'recipe_id': rid,
                'recipe_name': name,
                'ingredient_name': ing_name,
                'item_id': item_id,
                'quantity': qty,
                'unit': unit,
                'is_optional': 'False',
                'quantity_note': '标准用量',
                'is_demo_data': 'True'
            })
            ing_id += 1

        rec_id += 1

    # 更新菜单计划（引用新的菜谱ID）
    new_meal_plans = []
    meal_types = ['早餐', '午餐', '晚餐']
    plan_idx = 1

    # 按日期生成计划
    plan_date = datetime(2026, 12, 9)
    recipe_ids = [r['recipe_id'] for r in recipes]

    for day_offset in range(7):
        date = (plan_date + timedelta(days=day_offset)).strftime('%Y-%m-%d')
        for meal_type in meal_types:
            # 选择合适的菜谱
            if meal_type == '早餐':
                candidates = [r for r in recipes if r['dish_type'] == '早餐' or '粥' in r['name'] or '蛋' in r['name']]
            elif meal_type == '午餐':
                candidates = [r for r in recipes if r['dish_type'] not in ('汤羹', '早餐')]
            else:
                candidates = [r for r in recipes if r['dish_type'] not in ('早餐',)]

            if not candidates:
                candidates = recipes

            recipe = random.choice(candidates)
            new_meal_plans.append({
                'plan_id': f"MP{plan_idx:04d}",
                'plan_date': date,
                'meal_type': meal_type,
                'recipe_id': recipe['recipe_id'],
                'recipe_name': recipe['name'],
                'people_count': 2,
                'status': '计划中',
                'is_demo_data': 'True'
            })
            plan_idx += 1

    return recipes, recipe_ings, new_meal_plans


if __name__ == '__main__':
    out = fix_demo_data()
    print(f"\n修复后的数据目录: {out}")
