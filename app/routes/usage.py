"""领用记录已合并到物品与库存页的快捷领用"""
from flask import Blueprint, redirect, url_for

usage_bp = Blueprint('usage', __name__)


@usage_bp.route('/')
def list_usage():
    return redirect(url_for('items.list_items'))


@usage_bp.route('/add', methods=['GET', 'POST'])
def add_usage():
    return redirect(url_for('items.list_items'))


@usage_bp.route('/waste', methods=['GET', 'POST'])
def waste_record():
    return redirect(url_for('waste.index'))


@usage_bp.route('/return', methods=['GET', 'POST'])
def return_record():
    return redirect(url_for('items.list_items'))
