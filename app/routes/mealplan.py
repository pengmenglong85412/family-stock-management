"""菜单计划路由 - 双模式（按库存推荐 / 按剩菜规划）"""
from flask import Blueprint, render_template, request, jsonify, session, flash, redirect, url_for
from datetime import datetime, timedelta
from uuid import uuid4
from app.db import Database
from config import MAIN_DB
from app.services.inventory import RecipeService, parse_quantity

mealplan_bp = Blueprint('mealplan', __name__)

MEAL_TYPES = ['早餐', '午餐', '晚餐']


@mealplan_bp.route('/')
def list_plans():
    db = Database(MAIN_DB)
    start = request.args.get('start_date', datetime.now().strftime('%Y-%m-%d'))
    try:
        days = int(request.args.get('days', 7))
    except (TypeError, ValueError):
        days = 7
    days = max(1, min(days, 7))

    from_date = start
    to_date = (datetime.strptime(start, '%Y-%m-%d') + timedelta(days=days - 1)).strftime('%Y-%m-%d')

    plans = db.query(
        """SELECT mp.*, r.name as recipe_full_name, r.cuisine, r.dish_type
           FROM meal_plans mp LEFT JOIN recipes r ON mp.recipe_id = r.recipe_id
           WHERE date(mp.plan_date) >= date(?) AND date(mp.plan_date) <= date(?)
           ORDER BY mp.plan_date, CASE mp.meal_type
           WHEN '早餐' THEN 1 WHEN '午餐' THEN 2 WHEN '晚餐' THEN 3 ELSE 4 END""",
        (from_date, to_date)
    )

    ingredient_rows = db.query(
        """SELECT ri.recipe_id, ri.ingredient_name, ri.quantity, ri.unit,
                  ri.item_id, ri.original_item_id, i.is_active AS current_is_active
           FROM recipe_ingredients ri
           LEFT JOIN items i ON i.item_id = ri.item_id
           ORDER BY ri.recipe_id, ri.rowid"""
    )
    ingredients_by_recipe = {}
    for ing in ingredient_rows:
        ingredients_by_recipe.setdefault(ing['recipe_id'], []).append(ing)

    by_date = {}
    for p in plans:
        unavailable = []
        for ing in ingredients_by_recipe.get(p['recipe_id'], []):
            if ing.get('item_id') and ing.get('current_is_active') == 1:
                continue
            status = '已停用' if ing.get('item_id') else (
                '已删除' if ing.get('original_item_id') else '未关联')
            unavailable.append({
                'name': ing['ingredient_name'], 'quantity': ing['quantity'],
                'unit': ing['unit'], 'status': status,
            })
        p['unavailable_ings'] = unavailable
        by_date.setdefault(p['plan_date'], []).append(p)

    return render_template('mealplan/list.html',
                           plans=plans, by_date=by_date,
                           start_date=from_date, to_date=to_date, days=days)


def _mealtime_candidates(available, meal_type):
    if meal_type == '早餐':
        cands = [r for r in available
                 if '早餐' in (r.get('dish_type') or '')
                 or '粥' in r['name'] or '蛋' in r['name']
                 or '牛奶' in r['name'] or '小面' in r['name']]
    elif meal_type == '午餐':
        cands = [r for r in available
                 if (r.get('dish_type') or '') not in ('早餐', '汤羹')]
    else:
        cands = [r for r in available if (r.get('dish_type') or '') != '早餐']
    return cands or available


def _build_plan(available, days_count, people, start_date, max_repeat, mode):
    plan_items = []
    used_recipes = {}
    used_by_date = {}

    for day_offset in range(days_count):
        current_date = (datetime.strptime(start_date, '%Y-%m-%d')
                        + timedelta(days=day_offset)).strftime('%Y-%m-%d')
        used_by_date[current_date] = set()

        for mt in MEAL_TYPES:
            # 候选菜谱充足时，午餐安排两个菜；候选少时只安排一个
            dish_count = 2 if (mt == '午餐' and len(available) >= 4) else 1

            for _ in range(dish_count):
                candidates = _mealtime_candidates(available, mt)

                # 使用副本排序，避免修改共享候选列表
                ordered = sorted(
                    candidates,
                    key=lambda r: (
                        1 if r['recipe_id'] in used_by_date[current_date] else 0,
                        used_recipes.get(r['recipe_id'], 0),
                        -(r.get('used_count', 0) if mode == 'leftover' else 0),
                        r.get('missing', 0),
                        -r['match_score'],
                    )
                )

                selected = None
                for cand in ordered:
                    if used_recipes.get(cand['recipe_id'], 0) < max_repeat:
                        selected = cand
                        break

                if not selected:
                    break

                used_recipes[selected['recipe_id']] = used_recipes.get(selected['recipe_id'], 0) + 1
                used_by_date[current_date].add(selected['recipe_id'])
                plan_items.append({
                    'plan_date': current_date,
                    'meal_type': mt,
                    'recipe_id': selected['recipe_id'],
                    'recipe_name': selected['name'],
                    'people_count': people,
                    'match_score': selected['match_score'],
                    'used_leftovers': selected.get('used_leftovers', []),
                    'missing_ings': selected.get('missing_ings', []),
                })
    return plan_items


@mealplan_bp.route('/generate', methods=['GET', 'POST'])
def generate_plan():
    """自动生成菜单计划：mode=stock 按库存推荐；mode=leftover 按用户填写食材规划"""
    db = Database(MAIN_DB)
    rs = RecipeService(db)

    mode = request.values.get('mode', 'stock')
    if mode not in ('stock', 'leftover'):
        mode = 'stock'

    if request.method == 'POST':
        # 防重复提交
        token = request.form.get('form_token', '')
        issued = session.get('mealplan_tokens', [])
        if not token or token not in issued:
            flash('该生成请求已处理或已失效，请重新填写条件后再提交。', 'warning')
            return redirect(url_for('mealplan.generate_plan', mode=mode))
        issued.remove(token)
        session['mealplan_tokens'] = issued

        try:
            days_count = max(1, min(int(request.form.get('days', 3)), 3))
            people = max(1, min(int(request.form.get('people_count', 2)), 10))
            max_repeat = max(1, min(int(request.form.get('max_repeat', 1)), 5))
        except (TypeError, ValueError):
            flash('生成条件格式不正确，请检查天数、人数和重复次数。', 'error')
            return redirect(url_for('mealplan.generate_plan', mode=mode))

        start_date = request.form.get('start_date') or datetime.now().strftime('%Y-%m-%d')
        exclude_ingredients = [x.strip() for x in request.form.get('exclude_ings', '').split(',') if x.strip()]
        leftovers = []

        if mode == 'leftover':
            names = request.form.getlist('leftover_name')
            qtys = request.form.getlist('leftover_qty')
            units = request.form.getlist('leftover_unit')
            leftovers = []
            for idx, name in enumerate(names):
                name = (name or '').strip()
                if not name:
                    continue
                raw_quantity = (qtys[idx] if idx < len(qtys) else '') or ''
                unit = ((units[idx] if idx < len(units) else '') or '').strip()
                quantity = ''
                if str(raw_quantity).strip():
                    quantity, error = parse_quantity(raw_quantity, unit)
                    if error:
                        leftovers.append({'name': name, 'quantity': raw_quantity, 'unit': unit})
                        return render_template(
                            'mealplan/plan_result.html', plan_items=[], days=days_count,
                            people=people, start_date=start_date, mode=mode, saved=False,
                            leftovers=leftovers, error='「%s」%s' % (name, error)), 400
                leftovers.append({'name': name, 'quantity': quantity, 'unit': unit})

            if not leftovers:
                return render_template('mealplan/plan_result.html',
                                       plan_items=[], days=days_count, people=people,
                                       start_date=start_date, mode=mode, saved=False,
                                       leftovers=[],
                                       error='请至少填写一项你现有的食材/剩菜，再生成菜单。')

            matched = rs.match_by_leftover([x['name'] for x in leftovers], exclude_ingredients)
            available = [m for m in matched if m['used_count'] > 0 and m['missing'] <= 2]
            if not available:
                available = [m for m in matched if m['used_count'] > 0][:10]

            if not available:
                return render_template('mealplan/plan_result.html',
                                       plan_items=[], days=days_count, people=people,
                                       start_date=start_date, mode=mode, saved=False,
                                       leftovers=leftovers,
                                       error='没有找到能用到这些食材的菜谱。可以尝试减少忌口食材、换一种食材名称，或先在菜谱中心补充菜谱。')
        else:
            matched = rs.match_by_stock(people_count=people)
            available = [m for m in matched if m['can_make']]

            if exclude_ingredients:
                available = [
                    r for r in available
                    if not any(x in r.get('required_ings', []) for x in exclude_ingredients)
                ]

            if not available:
                return render_template('mealplan/plan_result.html',
                                       plan_items=[], days=days_count, people=people,
                                       start_date=start_date, mode=mode, saved=False,
                                       leftovers=[],
                                       error='当前库存无法匹配到可用菜谱，请先录入库存/购买记录，或减少排除食材后重试。')

        plan_items = _build_plan(available, days_count, people, start_date, max_repeat, mode)

        saved = 0
        for p in plan_items:
            plan_id = 'MP' + uuid4().hex[:12].upper()
            db.execute("""
                INSERT OR IGNORE INTO meal_plans
                (plan_id, plan_date, meal_type, recipe_id, recipe_name, people_count, status, is_demo_data)
                VALUES (?,?,?,?,?,?, '计划中', 0)
            """, (plan_id, p['plan_date'], p['meal_type'], p['recipe_id'],
                  p['recipe_name'], p['people_count']))
            saved += 1

        return render_template('mealplan/plan_result.html',
                               plan_items=plan_items, days=days_count,
                               people=people, start_date=start_date, mode=mode,
                               leftovers=leftovers,
                               error='' if plan_items else '没有合适的菜谱可生成计划，请调整条件后重试。',
                               saved=saved > 0, saved_count=saved)

    token = uuid4().hex
    tokens = session.get('mealplan_tokens', [])
    tokens.append(token)
    session['mealplan_tokens'] = tokens[-5:]
    return render_template('mealplan/generate.html',
                           form_token=token,
                           mode=mode,
                           today=datetime.now().strftime('%Y-%m-%d'))


@mealplan_bp.route('/<plan_id>/delete', methods=['POST'])
def delete_plan(plan_id):
    db = Database(MAIN_DB)
    db.execute("DELETE FROM meal_plans WHERE plan_id=?", (plan_id,))
    return jsonify({'success': True})
