"""库存计算和业务逻辑服务 - V2完整版"""
import sqlite3
from datetime import datetime, timedelta
from collections import defaultdict
from decimal import Decimal, InvalidOperation
import math
import re

# 离散计量单位：库存与录入数量按整数处理
DISCRETE_UNITS = {
    '个', '支', '张', '包', '瓶', '盒', '袋', '罐', '卷', '块', '根', '棵',
    '条', '把', '件', '双', '片', '粒', '只', '套', '台', '本', '册', '份',
    '碗', '杯', '听', '桶', '箱', '组', '枚', '颗', '副', '对', '节', '辆',
}

_QUANTITY_TEXT = re.compile(r'^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$')


def is_discrete_unit(unit):
    return (unit or '').strip() in DISCRETE_UNITS


def parse_quantity(raw, unit, allow_zero=False):
    """解析用户数量输入；非法离散小数直接拒绝，不做四舍五入修正。"""
    text = '' if raw is None else str(raw).strip()
    if not text or not _QUANTITY_TEXT.fullmatch(text):
        return None, '数量格式不正确'
    try:
        number = Decimal(text)
    except InvalidOperation:
        return None, '数量格式不正确'
    if not number.is_finite():
        return None, '数量格式不正确'
    if number < 0:
        return None, '数量不能为负数'
    if number == 0 and not allow_zero:
        return None, '数量必须大于 0'
    if is_discrete_unit(unit):
        if number != number.to_integral_value():
            return None, '该物品单位为「%s」，请填写整数' % unit
        return int(number), None
    normalized = number.normalize()
    if max(0, -normalized.as_tuple().exponent) > 3:
        return None, '连续单位数量最多保留 3 位小数'
    return float(number), None


def normalize_quantity(value, unit):
    """仅用于库存计算结果的展示精度，不用于接受或修正用户输入。"""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0
    if not math.isfinite(number):
        return 0
    if is_discrete_unit(unit):
        return int(round(number))
    return round(number, 3)


class InventoryService:
    """库存相关业务逻辑 - 完整流水计算"""

    def __init__(self, db):
        self.db = db

    def get_item_unit(self, item_id):
        row = self.db.query_one("SELECT unit FROM items WHERE item_id = ?", (item_id,))
        return row['unit'] if row else ''

    def calculate_stock(self, item_id):
        """
        计算当前库存 - 完整公式:
        期末库存 = 期初库存 + 购买入库 + 盘点增加 - 日常消耗 - 报损 - 退货 - 盘点减少
        """
        # 期初库存
        opening = self.db.query_one(
            "SELECT COALESCE(SUM(quantity), 0) as total FROM opening_inventories WHERE item_id = ?",
            (item_id,)
        )
        # 购买入库
        purchase = self.db.query_one(
            "SELECT COALESCE(SUM(quantity), 0) as total FROM purchase_batches WHERE item_id = ?",
            (item_id,)
        )
        # 日常消耗
        usage = self.db.query_one(
            "SELECT COALESCE(SUM(quantity), 0) as total FROM usage_records WHERE item_id = ?",
            (item_id,)
        )
        # 报损/浪费
        waste = self.db.query_one(
            "SELECT COALESCE(SUM(quantity), 0) as total FROM waste_records WHERE item_id = ?",
            (item_id,)
        )
        # 退货
        ret = self.db.query_one(
            "SELECT COALESCE(SUM(quantity), 0) as total FROM return_records WHERE item_id = ?",
            (item_id,)
        )
        # 库存调整
        adjust_add = self.db.query_one(
            "SELECT COALESCE(SUM(CASE WHEN delta_quantity > 0 THEN delta_quantity ELSE 0 END), 0) as total "
            "FROM inventory_adjustments WHERE item_id = ?", (item_id,)
        )
        adjust_sub = self.db.query_one(
            "SELECT COALESCE(SUM(CASE WHEN delta_quantity < 0 THEN ABS(delta_quantity) ELSE 0 END), 0) as total "
            "FROM inventory_adjustments WHERE item_id = ?", (item_id,)
        )

        stock = (
            (opening['total'] if opening else 0)
            + (purchase['total'] if purchase else 0)
            - (usage['total'] if usage else 0)
            - (waste['total'] if waste else 0)
            - (ret['total'] if ret else 0)
            + (adjust_add['total'] if adjust_add else 0)
            - (adjust_sub['total'] if adjust_sub else 0)
        )

        stock = max(0, stock)
        return normalize_quantity(stock, self.get_item_unit(item_id))

    def calculate_stock_at_date(self, item_id, target_date):
        """计算指定日期的库存（按时间聚合）"""
        target = target_date[:10] if len(target_date) >= 10 else target_date

        opening = self.db.query_one(
            "SELECT COALESCE(SUM(quantity), 0) as total FROM opening_inventories "
            "WHERE item_id = ? AND date(opening_date) <= date(?)",
            (item_id, target)
        )
        purchase = self.db.query_one(
            "SELECT COALESCE(SUM(quantity), 0) as total FROM purchase_batches "
            "WHERE item_id = ? AND date(purchase_date) <= date(?)",
            (item_id, target)
        )
        usage = self.db.query_one(
            "SELECT COALESCE(SUM(quantity), 0) as total FROM usage_records "
            "WHERE item_id = ? AND date(used_at) <= date(?)",
            (item_id, target)
        )
        waste = self.db.query_one(
            "SELECT COALESCE(SUM(quantity), 0) as total FROM waste_records "
            "WHERE item_id = ? AND date(waste_date) <= date(?)",
            (item_id, target)
        )
        ret = self.db.query_one(
            "SELECT COALESCE(SUM(quantity), 0) as total FROM return_records "
            "WHERE item_id = ? AND date(return_date) <= date(?)",
            (item_id, target)
        )

        stock = ((opening['total'] if opening else 0)
                 + (purchase['total'] if purchase else 0)
                 - (usage['total'] if usage else 0)
                 - (waste['total'] if waste else 0)
                 - (ret['total'] if ret else 0))
        stock = max(0, stock)
        return normalize_quantity(stock, self.get_item_unit(item_id))

    def get_stock_history(self, item_id, days=90):
        """获取库存变化历史（按天）"""
        end = datetime.now()
        start = end - timedelta(days=days)

        # 收集所有变动流水
        flows = []
        # 期初
        opening = self.db.query(
            "SELECT opening_date as date, quantity as qty, '期初入库' as type "
            "FROM opening_inventories WHERE item_id = ?", (item_id,)
        )
        for o in opening:
            flows.append((o['date'], o['qty'], o['type']))

        purchases = self.db.query(
            "SELECT purchase_date as date, quantity as qty, '购买入库' as type "
            "FROM purchase_batches WHERE item_id = ? AND date(purchase_date) >= date(?)",
            (item_id, start.strftime('%Y-%m-%d'))
        )
        for p in purchases:
            flows.append((p['date'], p['qty'], p['type']))

        usages = self.db.query(
            "SELECT used_at as date, -quantity as qty, '日常消耗' as type "
            "FROM usage_records WHERE item_id = ? AND date(used_at) >= date(?)",
            (item_id, start.strftime('%Y-%m-%d'))
        )
        for u in usages:
            flows.append((u['date'], u['qty'], u['type']))

        wastes = self.db.query(
            "SELECT waste_date as date, -quantity as qty, '食品报损' as type "
            "FROM waste_records WHERE item_id = ? AND date(waste_date) >= date(?)",
            (item_id, start.strftime('%Y-%m-%d'))
        )
        for w in wastes:
            flows.append((w['date'], w['qty'], w['type']))

        returns = self.db.query(
            "SELECT return_date as date, -quantity as qty, '退货出库' as type "
            "FROM return_records WHERE item_id = ? AND date(return_date) >= date(?)",
            (item_id, start.strftime('%Y-%m-%d'))
        )
        for r in returns:
            flows.append((r['date'], r['qty'], r['type']))

        # 排序并累计
        flows.sort(key=lambda x: x[0])

        # 计算每天的累计库存
        daily_stock = {}
        balance = self.db.query_one(
            "SELECT COALESCE(SUM(quantity), 0) as total FROM opening_inventories WHERE item_id = ?",
            (item_id,)
        )['total']

        for date, qty, typ in flows:
            date_key = date[:10]
            balance += qty
            daily_stock[date_key] = round(max(0, balance), 2)

        return daily_stock

    def get_all_stock(self):
        """获取所有物品的库存列表（不含价格与安全库存）"""
        items = self.db.query(
            """SELECT i.item_id, i.name, i.unit, i.category, i.is_active,
                      (SELECT MIN(pb.expiry_date) FROM purchase_batches pb
                       WHERE pb.item_id = i.item_id
                         AND pb.expiry_date IS NOT NULL AND TRIM(pb.expiry_date) != ''
                      ) AS expiry_date
               FROM items i WHERE i.is_active = 1"""
        )
        result = []
        for item in items:
            stock = self.calculate_stock(item['item_id'])
            item['current_stock'] = stock
            item['stock_status'] = '缺货' if stock <= 0 else '正常'
            result.append(item)
        return result

    def get_out_of_stock(self):
        """获取缺货物品"""
        return [s for s in self.get_all_stock() if s['stock_status'] == '缺货']

    def check_expiring_items(self, days=30):
        """检查即将/已经过期的购买批次（仅信息展示，不提醒、不扣库存）"""
        batches = self.db.query(
            """SELECT pb.purchase_id, pb.item_id, pb.quantity, pb.unit,
                      pb.purchase_date, pb.production_date, pb.expiry_date,
                      pb.batch_note, i.name, i.category
               FROM purchase_batches pb
               JOIN items i ON pb.item_id = i.item_id
               WHERE i.is_active = 1
                 AND pb.expiry_date IS NOT NULL AND TRIM(pb.expiry_date) != ''
               ORDER BY pb.expiry_date"""
        )
        result = []
        today = datetime.now()
        for batch in batches:
            try:
                expiry = datetime.strptime(batch['expiry_date'][:10], '%Y-%m-%d')
            except (ValueError, TypeError):
                batch['days_left'] = None
                batch['expiry_status'] = '未填写'
                result.append(batch)
                continue
            days_left = (expiry - today).days
            batch['days_left'] = days_left
            if days_left < 0:
                batch['expiry_status'] = '已过期'
            elif days_left <= days:
                batch['expiry_status'] = '即将过期'
            else:
                batch['expiry_status'] = '未过期'
            result.append(batch)
        return result


class PredictionService:
    """需求预测服务"""

    def __init__(self, db):
        self.db = db

    def get_daily_consumption(self, item_id, days=30):
        """获取按日聚合的消耗"""
        start = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
        records = self.db.query(
            "SELECT used_at, quantity FROM usage_records "
            "WHERE item_id = ? AND used_at >= ? ORDER BY used_at",
            (item_id, start)
        )
        daily = defaultdict(float)
        for r in records:
            date_key = r['used_at'][:10]
            daily[date_key] += r['quantity']
        return dict(daily)

    def predict_daily(self, item_id, window=30):
        """预测日均消耗（移动平均）"""
        daily = self.get_daily_consumption(item_id, window)
        data_days = len(daily)

        if data_days == 0:
            return {'daily_avg': 0, 'data_days': 0, 'window': window,
                    'reliable': False, 'msg': '历史数据不足'}

        total_qty = sum(daily.values())
        daily_avg = total_qty / window

        reliable = data_days >= window * 0.3
        msg = '' if reliable else f'仅 {data_days} 天有记录，预测仅供参考'

        return {'daily_avg': round(daily_avg, 4), 'data_days': data_days,
                'window': window, 'reliable': reliable, 'msg': msg}

    def predict_weighted(self, item_id, window=30):
        """加权移动平均（近期权重更高）"""
        daily = self.get_daily_consumption(item_id, window)
        data_days = len(daily)

        if data_days == 0:
            return {'daily_avg': 0, 'data_days': 0, 'reliable': False, 'msg': '历史数据不足'}

        today = datetime.now()
        w_sum = 0
        w_total = 0
        for date_str, qty in daily.items():
            try:
                d = datetime.strptime(date_str, '%Y-%m-%d')
                days_ago = (today - d).days
                weight = max(1, window - days_ago)
                w_sum += qty * weight
                w_total += weight
            except:
                continue

        daily_avg = w_sum / w_total if w_total else 0
        reliable = data_days >= window * 0.3
        msg = '' if reliable else f'仅 {data_days} 天有记录'

        return {'daily_avg': round(daily_avg, 4), 'data_days': data_days,
                'reliable': reliable, 'msg': msg}

    def get_exhaustion(self, item_id, current_stock):
        """预计耗尽日期（仅消耗趋势估算，不做补货建议）"""
        pred = self.predict_weighted(item_id, 30)
        if pred['daily_avg'] <= 0:
            return None

        days_left = current_stock / pred['daily_avg']
        exhaustion = datetime.now() + timedelta(days=days_left)

        return {
            'date': exhaustion.strftime('%Y-%m-%d'),
            'days_left': round(days_left, 1),
            'daily_avg': pred['daily_avg'],
            'reliable': pred['reliable'],
            'msg': pred['msg']
        }

    def detect_anomaly(self, item_id):
        """异常消耗检测"""
        pred_7 = self.predict_daily(item_id, 7)
        pred_30 = self.predict_daily(item_id, 30)

        if pred_30['data_days'] < 10 or pred_7['data_days'] < 3:
            return None

        if pred_30['daily_avg'] > 0 and pred_7['daily_avg'] > pred_30['daily_avg'] * 1.5:
            return {
                'message': f"近7天日均消耗 {pred_7['daily_avg']} 高于近30天基准 {pred_30['daily_avg']}，可能存在异常消耗",
                'seven_day_avg': pred_7['daily_avg'],
                'thirty_day_avg': pred_30['daily_avg']
            }
        return None


class WasteAnalysisService:
    """闲置与浪费分析"""

    def __init__(self, db):
        self.db = db

    def get_idle_items(self, days=30):
        """长期未使用物品"""
        cutoff = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
        items = self.db.query(
            """SELECT i.*, (SELECT MAX(used_at) FROM usage_records WHERE item_id = i.item_id) as last_used
               FROM items i WHERE i.is_active = 1"""
        )
        idle = []
        for item in items:
            lu = item.get('last_used')
            if lu is None or lu < cutoff:
                inv = InventoryService(self.db)
                item['current_stock'] = inv.calculate_stock(item['item_id'])
                idle.append(item)
        return idle

    def get_waste_summary(self, days=90):
        start = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
        waste = self.db.query(
            """SELECT w.*,
                      COALESCE(NULLIF(w.item_name, ''), i.name, '未知物品') AS name,
                      COALESCE(NULLIF(w.item_category, ''), i.category, '未分类') AS category
               FROM waste_records w
               LEFT JOIN items i ON w.item_id = i.item_id
               WHERE w.waste_date >= ? ORDER BY w.waste_date DESC""",
            (start,)
        )
        total_qty = sum(w['quantity'] for w in waste)
        by_reason = defaultdict(lambda: {'count': 0, 'quantity': 0})
        by_cat = defaultdict(lambda: {'count': 0, 'quantity': 0})
        for w in waste:
            r = w.get('reason', '未分类') or '未分类'
            c = w.get('category', '未分类') or '未分类'
            by_reason[r]['count'] += 1
            by_reason[r]['quantity'] += w['quantity']
            by_cat[c]['count'] += 1
            by_cat[c]['quantity'] += w['quantity']

        return {
            'records': waste,
            'total_qty': round(total_qty, 2), 'count': len(waste),
            'by_reason': dict(by_reason), 'by_category': dict(by_cat)
        }

    def get_repeat_purchases(self):
        """重复购买分析（兼容旧版SQLite）"""
        items = self.db.query(
            """SELECT i.item_id, i.name, i.unit,
                      COUNT(p.purchase_id) as purchase_count,
                      SUM(p.quantity) as total_purchased
               FROM items i
               JOIN purchase_batches p ON i.item_id = p.item_id
               WHERE i.is_active = 1
               GROUP BY i.item_id HAVING purchase_count >= 3
               ORDER BY purchase_count DESC"""
        )
        return items


class RecipeService:
    """菜谱服务"""

    def __init__(self, db):
        self.db = db

    def get_all(self):
        return self.db.query("SELECT * FROM recipes ORDER BY name")

    def search(self, keyword='', cuisine='', dish_type='', exclude_ings=None):
        sql = "SELECT * FROM recipes WHERE 1=1"
        params = []
        if keyword:
            sql += " AND (name LIKE ? OR ingredients_text LIKE ?)"
            params.extend([f'%{keyword}%', f'%{keyword}%'])
        if cuisine:
            sql += " AND cuisine LIKE ?"
            params.append(f'%{cuisine}%')
        if dish_type:
            sql += " AND dish_type = ?"
            params.append(dish_type)

        recipes = self.db.query(sql, params)

        if exclude_ings:
            recipes = [r for r in recipes
                       if not any(ing.lower() in r.get('ingredients_text', '').lower()
                                  for ing in exclude_ings)]
        return recipes

    def get_ingredients(self, recipe_id):
        return self.db.query(
            """SELECT ri.*, i.is_active AS current_is_active
               FROM recipe_ingredients ri
               LEFT JOIN items i ON i.item_id = ri.item_id
               WHERE ri.recipe_id = ? ORDER BY ri.rowid""",
            (recipe_id,),
        )

    def _alias_map(self):
        """名称/别名 → 标准物品名，用于食材匹配"""
        import re as _re
        mapping = {}
        rows = self.db.query("SELECT name, alias FROM items WHERE is_active = 1")
        for r in rows:
            std = (r['name'] or '').strip().lower()
            if not std:
                continue
            mapping[std] = std
            for alias in _re.split(r'[/、,，;；\s]+', r.get('alias') or ''):
                alias = alias.strip().lower()
                if alias:
                    mapping[alias] = std
        return mapping

    @staticmethod
    def _name_matches(name, candidates, alias_map):
        """剩菜模式仅做精确名称/别名归一化，避免模糊匹配错用食材。"""
        n = (name or '').strip().lower()
        key = alias_map.get(n, n)
        for cand in candidates:
            c = (cand or '').strip().lower()
            ck = alias_map.get(c, c)
            if n and c and key == ck:
                return True
        return False

    def match_by_leftover(self, leftover_names, exclude_ings=None):
        """按用户填写的剩菜/现有食材匹配菜谱（不读取库存）"""
        leftovers = [x.strip() for x in (leftover_names or []) if x and x.strip()]
        exclude_ings = [x.strip() for x in (exclude_ings or []) if x and x.strip()]
        alias_map = self._alias_map()

        results = []
        for r in self.get_all():
            ings = self.get_ingredients(r['recipe_id'])
            required = [i for i in ings if not i.get('is_optional')]
            optional = [i for i in ings if i.get('is_optional')]
            if not required:
                continue

            if exclude_ings and any(
                    any(self._name_matches(i['ingredient_name'], [ex], alias_map) for ex in exclude_ings)
                    for i in required):
                continue

            used, missing = [], []
            for ing in required:
                if self._name_matches(ing['ingredient_name'], leftovers, alias_map):
                    used.append(ing['ingredient_name'])
                else:
                    missing.append(ing['ingredient_name'])

            results.append({
                **r,
                'used_leftovers': used,
                'used_count': len(used),
                'missing': len(missing),
                'missing_ings': missing,
                'required_ings': [i['ingredient_name'] for i in required],
                'optional_ings': [i['ingredient_name'] for i in optional],
                'match_score': round(len(used) / len(required), 2),
                'can_make': len(missing) == 0,
            })

        return sorted(results, key=lambda x: (-x['used_count'], x['missing'], -x['match_score']))

    def match_by_stock(self, people_count=None):
        """仅以 item_id 对当前启用库存匹配，且食材用量必须明确并充足。"""
        inv = InventoryService(self.db)
        stock_by_id = {s['item_id']: s for s in inv.get_all_stock()}

        recipes = self.get_all()
        results = []
        for r in recipes:
            ings = self.get_ingredients(r['recipe_id'])
            matched = 0
            missing_ings = []
            required = [i for i in ings if not i.get('is_optional')]
            optional = [i for i in ings if i.get('is_optional')]
            servings = r.get('servings') or 1

            def in_stock(ing):
                stock = stock_by_id.get(ing.get('item_id'))
                if not stock or stock['current_stock'] <= 0 or ing.get('quantity') is None:
                    return False
                if ing.get('unit') and ing['unit'] != stock['unit']:
                    return False
                required_qty = float(ing['quantity'])
                if people_count:
                    required_qty *= people_count / servings
                return required_qty > 0 and stock['current_stock'] + 1e-9 >= required_qty

            for ing in required:
                if in_stock(ing):
                    matched += 1
                else:
                    missing_ings.append(ing['ingredient_name'])

            total = len(required)
            missing = len(missing_ings)
            results.append({
                **r,
                'matched': matched, 'missing': missing,
                'match_score': round(matched / total, 2) if total else 0,
                'missing_ings': missing_ings,
                'required_ings': [i['ingredient_name'] for i in required],
                'optional_ings': [i['ingredient_name'] for i in optional],
                'can_make': total > 0 and matched == total,
            })
        return sorted(results, key=lambda x: -x['match_score'])


class DataQualityService:
    """数据质量检查"""

    def __init__(self, db):
        self.db = db

    def run_checks(self):
        issues = []

        # 1. 消耗量超过可用库存
        inv = InventoryService(self.db)
        items = self.db.query("SELECT item_id, name FROM items WHERE is_active = 1")
        for item in items:
            stock = inv.calculate_stock(item['item_id'])
            if stock < -0.001:
                issues.append({'type': '负库存', 'severity': '高',
                               'item': item['name'], 'detail': f'库存={stock}'})

        # 2. 单位不一致检查
        bad_units = self.db.query(
            """SELECT u.item_id, u.item_name, u.unit as usage_unit,
                      p.unit as purchase_unit
               FROM usage_records u
               JOIN purchase_batches p ON u.item_id = p.item_id
               JOIN items i ON u.item_id = i.item_id
               WHERE i.is_active = 1 AND u.unit != p.unit
               GROUP BY u.item_id LIMIT 10"""
        )
        for u in bad_units:
            issues.append({'type': '单位不一致', 'severity': '中',
                           'item': u['item_name'],
                           'detail': f"购买单位={u['purchase_unit']}, 消耗单位={u['usage_unit']}"})

        # 3. 缺少保质期
        no_expiry = self.db.query_one(
            """SELECT COUNT(*) as cnt FROM purchase_batches p
               JOIN items i ON p.item_id = i.item_id
               WHERE i.is_active = 1 AND p.expiry_date = ''"""
        )
        if no_expiry and no_expiry.get('cnt', 0) > 0:
            issues.append({'type': '缺少保质期信息', 'severity': '低',
                           'item': '-', 'detail': f'{no_expiry["cnt"]} 条记录未填写保质期'})

        # 4. 菜谱食材缺少用量
        no_qty = self.db.query_one(
            "SELECT COUNT(*) as cnt FROM recipe_ingredients WHERE quantity IS NULL"
        )
        if no_qty and no_qty.get('cnt', 0) > 0:
            issues.append({'type': '菜谱食材无用量', 'severity': '低',
                           'item': '-', 'detail': f'{no_qty["cnt"]} 条食材记录无用量'})

        # 6. 消耗记录早于第一笔购买
        early_usage = self.db.query(
            """SELECT u.item_name, u.used_at as usage_date,
                      (SELECT MIN(purchase_date) FROM purchase_batches p WHERE p.item_id = u.item_id) as first_purchase
               FROM usage_records u
               JOIN items i ON u.item_id = i.item_id
               WHERE i.is_active = 1
                 AND date(u.used_at) < (SELECT MIN(purchase_date) FROM purchase_batches p WHERE p.item_id = u.item_id)
                 AND NOT EXISTS (SELECT 1 FROM opening_inventories oi WHERE oi.item_id = u.item_id)
               GROUP BY u.item_id LIMIT 5"""
        )
        for e in early_usage:
            issues.append({'type': '消耗早于购买且无期初', 'severity': '高',
                           'item': e['item_name'],
                           'detail': f"最早使用{e['usage_date']}, 最早购买{e['first_purchase']}"})

        return {
            'total_issues': len(issues),
            'by_severity': {
                '高': sum(1 for i in issues if i['severity'] == '高'),
                '中': sum(1 for i in issues if i['severity'] == '中'),
                '低': sum(1 for i in issues if i['severity'] == '低')
            },
            'issues': issues
        }
