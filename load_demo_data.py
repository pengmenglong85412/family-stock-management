"""演示数据加载器 - V2完整版"""
import os
import sys
import csv
import json
import sqlite3
import shutil
from datetime import datetime
from config import DEMO_DIR, MAIN_DB
from app.db import Database


def read_csv(filepath):
    """读取CSV文件"""
    if not os.path.exists(filepath):
        return []
    with open(filepath, 'r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        return list(reader)


def safe_float(val, default=0):
    """安全转换浮点数"""
    try:
        v = str(val).strip()
        if v == '':
            return default
        return float(v)
    except (ValueError, TypeError):
        return default


def safe_int(val, default=0):
    """安全转换整数"""
    try:
        v = str(val).strip()
        if v == '':
            return default
        return int(float(v))
    except (ValueError, TypeError):
        return default


def load_demo_data(target_db=None):
    """
    加载修复后的演示数据
    """
    if target_db is None:
        target_db = MAIN_DB

    demo_source = DEMO_DIR
    if not os.path.exists(demo_source):
        return False, f"演示数据目录不存在: {demo_source}"

    # 读取所有CSV文件
    items_csv = read_csv(os.path.join(demo_source, '物品基础信息.csv'))
    opening_csv = read_csv(os.path.join(demo_source, '期初库存.csv'))
    purchases_csv = read_csv(os.path.join(demo_source, '购买批次.csv'))
    usage_csv = read_csv(os.path.join(demo_source, '历史消耗记录.csv'))
    waste_csv = read_csv(os.path.join(demo_source, '浪费记录.csv'))
    returns_csv = read_csv(os.path.join(demo_source, '退货记录.csv'))
    recipes_csv = read_csv(os.path.join(demo_source, '菜谱主表.csv'))
    recipe_ing_csv = read_csv(os.path.join(demo_source, '菜谱食材关联.csv'))
    meal_plan_csv = read_csv(os.path.join(demo_source, '示例菜单计划.csv'))

    print(f"读取演示数据:")
    print(f"  {len(items_csv)} 物品, {len(opening_csv)} 期初库存, {len(purchases_csv)} 购买批次")
    print(f"  {len(usage_csv)} 消耗, {len(waste_csv)} 浪费, {len(returns_csv)} 退货")
    print(f"  {len(recipes_csv)} 菜谱, {len(recipe_ing_csv)} 食材关联, {len(meal_plan_csv)} 菜单计划")

    try:
        db = Database(target_db)

        # 幂等性检查
        existing = db.query_one("SELECT COUNT(*) as cnt FROM items WHERE is_demo_data = 1")
        if existing and existing['cnt'] > 0:
            return False, "演示数据已加载。如需重置请使用'重置演示数据'功能。"

        with db.get_conn() as conn:
            # 1. 物品基础信息
            for row in items_csv:
                conn.execute("""
                    INSERT OR IGNORE INTO items
                    (item_id, name, category, unit, specification, storage_note, alias,
                     is_active, is_demo_data)
                    VALUES (?,?,?,?,?,?,?,1,1)
                """, (
                    row.get('item_id', ''), row.get('name', ''),
                    row.get('category', '食品'), row.get('unit', '个'),
                    row.get('specification', ''),
                    row.get('storage_note', ''), row.get('alias', '')
                ))

            # 2. 期初库存（独立库存来源）
            for row in opening_csv:
                conn.execute("""
                    INSERT OR IGNORE INTO opening_inventories
                    (opening_id, item_id, item_name, opening_date, quantity, unit,
                     source, note, is_demo_data)
                    VALUES (?,?,?,?,?,?,?,?,1)
                """, (
                    row.get('opening_id', ''), row.get('item_id', ''), row.get('item_name', ''),
                    row.get('opening_date', ''),
                    safe_float(row.get('quantity', 0)), row.get('unit', '个'),
                    row.get('source', ''), row.get('note', '')
                ))

            # 3. 购买批次
            for row in purchases_csv:
                conn.execute("""
                    INSERT OR IGNORE INTO purchase_batches
                    (purchase_id, item_id, item_name, purchase_date, quantity, unit,
                     production_date, expiry_date, batch_note, is_demo_data)
                    VALUES (?,?,?,?,?,?,?,?,?,1)
                """, (
                    row.get('purchase_id', ''), row.get('item_id', ''), row.get('item_name', ''),
                    row.get('purchase_date', ''),
                    safe_float(row.get('quantity', 0)), row.get('unit', '个'),
                    row.get('production_date', ''), row.get('expiry_date', ''),
                    row.get('batch_note', '')
                ))

            # 4. 消耗记录
            for row in usage_csv:
                conn.execute("""
                    INSERT OR IGNORE INTO usage_records
                    (usage_id, item_id, item_name, used_at, quantity, unit,
                     usage_type, recipe_id, note, is_demo_data)
                    VALUES (?,?,?,?,?,?,?,?,?,1)
                """, (
                    row.get('usage_id', ''), row.get('item_id', ''), row.get('item_name', ''),
                    row.get('used_at', ''),
                    safe_float(row.get('quantity', 0)), row.get('unit', '个'),
                    row.get('usage_type', '日常使用'), row.get('recipe_id', ''), row.get('note', '')
                ))

            # 5. 浪费记录
            for row in waste_csv:
                conn.execute("""
                    INSERT OR IGNORE INTO waste_records
                    (waste_id, item_id, item_name, waste_date, quantity, unit,
                     reason, note, is_demo_data)
                    VALUES (?,?,?,?,?,?,?,?,1)
                """, (
                    row.get('waste_id', ''), row.get('item_id', ''), row.get('item_name', ''),
                    row.get('waste_date', ''),
                    safe_float(row.get('quantity', 0)), row.get('unit', '个'),
                    row.get('reason', ''), row.get('note', '')
                ))

            # 6. 退货记录
            for row in returns_csv:
                conn.execute("""
                    INSERT OR IGNORE INTO return_records
                    (return_id, item_id, item_name, return_date, quantity, unit,
                     reason, note, is_demo_data)
                    VALUES (?,?,?,?,?,?,?,?,1)
                """, (
                    row.get('return_id', ''), row.get('item_id', ''), row.get('item_name', ''),
                    row.get('return_date', ''),
                    safe_float(row.get('quantity', 0)), row.get('unit', '个'),
                    row.get('reason', ''), row.get('note', '')
                ))

            # 7. 菜谱主表
            for row in recipes_csv:
                conn.execute("""
                    INSERT OR IGNORE INTO recipes
                    (recipe_id, name, cuisine, dish_type, flavor, cook_method,
                     cook_time, servings, ingredients_text, steps, data_source,
                     data_quality, has_quantity_info, is_demo_data)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,1)
                """, (
                    row.get('recipe_id', ''), row.get('name', ''),
                    row.get('cuisine', ''), row.get('dish_type', ''),
                    row.get('flavor', ''), row.get('cook_method', ''),
                    row.get('cook_time', ''),
                    safe_int(row.get('servings', 2)),
                    row.get('ingredients_text', ''), row.get('steps', ''),
                    row.get('data_source', ''), row.get('data_quality', ''),
                    1 if row.get('has_quantity_info', 'False').lower() == 'true' else 0
                ))

            # 8. 菜谱食材关联
            for row in recipe_ing_csv:
                qty = row.get('quantity', '')
                qty_val = safe_float(qty) if qty and str(qty).strip() else None
                conn.execute("""
                    INSERT INTO recipe_ingredients
                    (recipe_id, recipe_name, ingredient_name, item_id, quantity,
                     unit, is_optional, quantity_note, is_demo_data)
                    VALUES (?,?,?,?,?,?,?,?,1)
                """, (
                    row.get('recipe_id', ''), row.get('recipe_name', ''),
                    row.get('ingredient_name', ''), row.get('item_id', '') or None,
                    qty_val, row.get('unit', ''),
                    1 if row.get('is_optional', 'False').lower() == 'true' else 0,
                    row.get('quantity_note', '')
                ))

            # 9. 菜单计划
            for row in meal_plan_csv:
                conn.execute("""
                    INSERT OR IGNORE INTO meal_plans
                    (plan_id, plan_date, meal_type, recipe_id, recipe_name,
                     people_count, status, is_demo_data)
                    VALUES (?,?,?,?,?,?,?,1)
                """, (
                    row.get('plan_id', ''), row.get('plan_date', ''),
                    row.get('meal_type', ''), row.get('recipe_id', ''),
                    row.get('recipe_name', ''),
                    safe_int(row.get('people_count', 2)),
                    row.get('status', '计划中')
                ))

        print("演示数据加载完成！")
        return True, (f"成功加载 {len(items_csv)} 种物品、{len(opening_csv)} 条期初库存、"
                     f"{len(purchases_csv)} 条购买、{len(usage_csv)} 条消耗、"
                     f"{len(waste_csv)} 条浪费、{len(returns_csv)} 条退货、"
                     f"{len(recipes_csv)} 个菜谱、{len(meal_plan_csv)} 条菜单计划")

    except Exception as e:
        import traceback
        traceback.print_exc()
        return False, f"加载演示数据失败: {str(e)}"


def reset_demo_data(target_db=None):
    """重置（删除）演示数据 - 只删 is_demo_data=1"""
    if target_db is None:
        target_db = MAIN_DB

    try:
        db = Database(target_db)
        with db.get_conn() as conn:
            conn.execute("DELETE FROM recipe_ingredients WHERE is_demo_data = 1")
            conn.execute("DELETE FROM meal_plans WHERE is_demo_data = 1")
            conn.execute("DELETE FROM recipes WHERE is_demo_data = 1")
            conn.execute("DELETE FROM usage_records WHERE is_demo_data = 1")
            conn.execute("DELETE FROM purchase_batches WHERE is_demo_data = 1")
            conn.execute("DELETE FROM opening_inventories WHERE is_demo_data = 1")
            conn.execute("DELETE FROM waste_records WHERE is_demo_data = 1")
            conn.execute("DELETE FROM return_records WHERE is_demo_data = 1")
            conn.execute("DELETE FROM inventory_adjustments WHERE is_demo_data = 1")
            conn.execute("DELETE FROM items WHERE is_demo_data = 1")
        return True, "演示数据已重置"
    except Exception as e:
        return False, f"重置失败: {str(e)}"


def check_demo_status(target_db=None):
    """检查演示数据状态"""
    if target_db is None:
        target_db = MAIN_DB
    try:
        db = Database(target_db)
        tables = ['items', 'opening_inventories', 'purchase_batches', 'usage_records',
                  'waste_records', 'return_records', 'recipes', 'recipe_ingredients', 'meal_plans']
        counts = {}
        for t in tables:
            try:
                row = db.query_one(f"SELECT COUNT(*) as cnt FROM {t} WHERE is_demo_data = 1")
                counts[t] = row['cnt'] if row else 0
            except:
                counts[t] = 0
        total = sum(counts.values())
        return {'loaded': total > 0, 'counts': counts, 'total': total}
    except Exception as e:
        return {'loaded': False, 'error': str(e)}


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'load'
    if cmd == 'load':
        ok, msg = load_demo_data()
    elif cmd == 'reset':
        ok, msg = reset_demo_data()
    elif cmd == 'status':
        print(json.dumps(check_demo_status(), ensure_ascii=False, indent=2))
        sys.exit(0)
    else:
        print("用法: python load_demo_data.py [load|reset|status]")
        sys.exit(1)
    print(msg)
    sys.exit(0 if ok else 1)
