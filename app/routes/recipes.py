"""菜谱中心路由"""
from flask import Blueprint, render_template, request, jsonify
from app.db import Database
from config import MAIN_DB
from app.services.inventory import RecipeService, InventoryService

recipes_bp = Blueprint('recipes', __name__)


def _attach_ingredients(db, recipes):
    """为菜谱批量附加结构化食材与用量"""
    rows = db.query(
        """SELECT recipe_id, ingredient_name, quantity, unit, is_optional
           FROM recipe_ingredients ORDER BY recipe_id, rowid"""
    )
    mapping = {}
    for ing in rows:
        mapping.setdefault(ing['recipe_id'], []).append(ing)
    for r in recipes:
        r['ingredients_detail'] = mapping.get(r['recipe_id'], [])
    return recipes


@recipes_bp.route('/')
def list_recipes():
    db = Database(MAIN_DB)
    rs = RecipeService(db)

    keyword = request.args.get('keyword', '')
    cuisine = request.args.get('cuisine', '')
    dish_type = request.args.get('dish_type', '')

    # 筛选菜谱
    recipes = rs.search(keyword=keyword, cuisine=cuisine, dish_type=dish_type)
    _attach_ingredients(db, recipes)

    # 获取所有菜系和类型
    cuisines = sorted(set(r['cuisine'] for r in rs.get_all() if r['cuisine']))
    dish_types = sorted(set(r['dish_type'] for r in rs.get_all() if r['dish_type']))

    return render_template('recipes/list.html',
                           recipes=recipes,
                           cuisines=cuisines,
                           dish_types=dish_types,
                           selected_cuisine=cuisine,
                           selected_type=dish_type,
                           keyword=keyword)


@recipes_bp.route('/match')
def match_by_stock():
    """根据库存匹配菜谱"""
    db = Database(MAIN_DB)
    rs = RecipeService(db)
    ms = rs.match_by_stock()
    _attach_ingredients(db, ms)

    tab = request.args.get('tab', 'all')
    if tab == 'can_make':
        ms = [m for m in ms if m['can_make']]
    elif tab == 'missing_few':
        ms = [m for m in ms if 0 < m['missing'] <= 2]
    elif tab == 'missing_many':
        ms = [m for m in ms if m['missing'] > 2]

    return render_template('recipes/match.html', recipes=ms, tab=tab)


@recipes_bp.route('/<recipe_id>')
def recipe_detail(recipe_id):
    db = Database(MAIN_DB)
    rs = RecipeService(db)
    recipe = db.query_one("SELECT * FROM recipes WHERE recipe_id=?", (recipe_id,))
    if not recipe:
        from flask import redirect, url_for
        return redirect(url_for('recipes.list_recipes'))

    ingredients = rs.get_ingredients(recipe_id)

    # 库存匹配情况
    inv = InventoryService(db)
    stock_map = {s['name']: s for s in inv.get_all_stock() if s['current_stock'] > 0}
    for ing in ingredients:
        ing['in_stock'] = ing['ingredient_name'] in stock_map

    return render_template('recipes/detail.html', recipe=recipe, ingredients=ingredients)
