"""购买记录路由"""
from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from datetime import datetime
from uuid import uuid4
from app.db import Database
from config import MAIN_DB

purchases_bp = Blueprint('purchases', __name__)


@purchases_bp.route('/')
def list_purchases():
    """购买记录已合并到物品与库存页的入库操作"""
    from flask import flash
    flash('购买记录已合并到「物品与库存」，请在物品行直接入库。', 'info')
    return redirect(url_for('items.list_items'))


@purchases_bp.route('/add', methods=['GET', 'POST'])
def add_purchase():
    """入库已合并到物品行内快捷操作"""
    from flask import flash
    flash('请在「物品与库存」列表中选择物品，点击「入库」。', 'info')
    return redirect(url_for('items.list_items'))


@purchases_bp.route('/<purchase_id>/delete', methods=['POST'])
def delete_purchase(purchase_id):
    db = Database(MAIN_DB)
    db.execute("DELETE FROM purchase_batches WHERE purchase_id=?", (purchase_id,))
    return jsonify({'success': True})
