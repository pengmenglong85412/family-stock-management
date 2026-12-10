"""数据库操作模块 - V2完整版"""
import sqlite3
import os
import threading
from contextlib import contextmanager

_db_lock = threading.Lock()

SCHEMA_SQL = """
-- ============================================
-- 物品基础信息表
-- ============================================
CREATE TABLE IF NOT EXISTS items (
    item_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT '食品',
    unit TEXT NOT NULL,
    specification TEXT DEFAULT '',
    storage_note TEXT DEFAULT '',
    alias TEXT DEFAULT '',
    is_active INTEGER DEFAULT 1,
    is_demo_data INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

-- ============================================
-- 期初库存表（独立来源，不统计为购买支出）
-- ============================================
CREATE TABLE IF NOT EXISTS opening_inventories (
    opening_id TEXT PRIMARY KEY,
    item_id TEXT DEFAULT NULL,
    original_item_id TEXT DEFAULT '',
    item_name TEXT DEFAULT '',
    item_category TEXT DEFAULT '',
    opening_date TEXT NOT NULL,
    quantity REAL NOT NULL,
    unit TEXT NOT NULL,
    source TEXT DEFAULT '',
    note TEXT DEFAULT '',
    is_demo_data INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (item_id) REFERENCES items(item_id) ON DELETE SET NULL
);

-- ============================================
-- 购买批次表
-- ============================================
CREATE TABLE IF NOT EXISTS purchase_batches (
    purchase_id TEXT PRIMARY KEY,
    item_id TEXT DEFAULT NULL,
    original_item_id TEXT DEFAULT '',
    item_name TEXT DEFAULT '',
    item_category TEXT DEFAULT '',
    purchase_date TEXT NOT NULL,
    quantity REAL NOT NULL,
    unit TEXT NOT NULL,
    production_date TEXT DEFAULT '',
    expiry_date TEXT DEFAULT '',
    batch_note TEXT DEFAULT '',
    is_demo_data INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (item_id) REFERENCES items(item_id) ON DELETE SET NULL
);

-- ============================================
-- 消耗记录表
-- ============================================
CREATE TABLE IF NOT EXISTS usage_records (
    usage_id TEXT PRIMARY KEY,
    item_id TEXT DEFAULT NULL,
    original_item_id TEXT DEFAULT '',
    item_name TEXT DEFAULT '',
    item_category TEXT DEFAULT '',
    used_at TEXT NOT NULL,
    quantity REAL NOT NULL,
    unit TEXT NOT NULL,
    usage_type TEXT DEFAULT '日常使用',
    recipe_id TEXT DEFAULT '',
    note TEXT DEFAULT '',
    is_demo_data INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (item_id) REFERENCES items(item_id) ON DELETE SET NULL
);

-- ============================================
-- 库存调整/盘点记录表
-- ============================================
CREATE TABLE IF NOT EXISTS inventory_adjustments (
    adjust_id TEXT PRIMARY KEY,
    item_id TEXT DEFAULT NULL,
    original_item_id TEXT DEFAULT '',
    item_name TEXT DEFAULT '',
    item_category TEXT DEFAULT '',
    unit TEXT DEFAULT '',
    adjust_date TEXT NOT NULL,
    adjust_type TEXT NOT NULL,
    before_quantity REAL DEFAULT 0,
    after_quantity REAL DEFAULT 0,
    delta_quantity REAL DEFAULT 0,
    reason TEXT DEFAULT '',
    note TEXT DEFAULT '',
    is_demo_data INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (item_id) REFERENCES items(item_id) ON DELETE SET NULL
);

-- ============================================
-- 浪费/报损记录表
-- ============================================
CREATE TABLE IF NOT EXISTS waste_records (
    waste_id TEXT PRIMARY KEY,
    item_id TEXT DEFAULT NULL,
    original_item_id TEXT DEFAULT '',
    item_name TEXT DEFAULT '',
    item_category TEXT DEFAULT '',
    waste_date TEXT NOT NULL,
    quantity REAL NOT NULL,
    unit TEXT NOT NULL,
    reason TEXT DEFAULT '',
    note TEXT DEFAULT '',
    is_demo_data INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (item_id) REFERENCES items(item_id) ON DELETE SET NULL
);

-- ============================================
-- 退货记录表（新增）
-- ============================================
CREATE TABLE IF NOT EXISTS return_records (
    return_id TEXT PRIMARY KEY,
    item_id TEXT DEFAULT NULL,
    original_item_id TEXT DEFAULT '',
    item_name TEXT DEFAULT '',
    item_category TEXT DEFAULT '',
    return_date TEXT NOT NULL,
    quantity REAL NOT NULL,
    unit TEXT NOT NULL,
    reason TEXT DEFAULT '',
    note TEXT DEFAULT '',
    is_demo_data INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (item_id) REFERENCES items(item_id) ON DELETE SET NULL
);

-- ============================================
-- 菜谱主表
-- ============================================
CREATE TABLE IF NOT EXISTS recipes (
    recipe_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    cuisine TEXT DEFAULT '',
    dish_type TEXT DEFAULT '',
    flavor TEXT DEFAULT '',
    cook_method TEXT DEFAULT '',
    cook_time TEXT DEFAULT '',
    servings INTEGER DEFAULT 2,
    ingredients_text TEXT DEFAULT '',
    steps TEXT DEFAULT '',
    data_source TEXT DEFAULT '',
    data_quality TEXT DEFAULT '',
    has_quantity_info INTEGER DEFAULT 0,
    is_demo_data INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

-- ============================================
-- 菜谱食材关联表
-- ============================================
CREATE TABLE IF NOT EXISTS recipe_ingredients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipe_id TEXT NOT NULL,
    recipe_name TEXT DEFAULT '',
    ingredient_name TEXT NOT NULL,
    item_id TEXT DEFAULT NULL,
    original_item_id TEXT DEFAULT '',
    item_category TEXT DEFAULT '',
    quantity REAL,
    unit TEXT DEFAULT '',
    is_optional INTEGER DEFAULT 0,
    quantity_note TEXT DEFAULT '',
    is_demo_data INTEGER DEFAULT 0,
    FOREIGN KEY (recipe_id) REFERENCES recipes(recipe_id) ON DELETE CASCADE,
    FOREIGN KEY (item_id) REFERENCES items(item_id) ON DELETE SET NULL
);

-- ============================================
-- 菜单计划表
-- ============================================
CREATE TABLE IF NOT EXISTS meal_plans (
    plan_id TEXT PRIMARY KEY,
    plan_date TEXT NOT NULL,
    meal_type TEXT DEFAULT '',
    recipe_id TEXT DEFAULT '',
    recipe_name TEXT DEFAULT '',
    people_count INTEGER DEFAULT 2,
    status TEXT DEFAULT '计划中',
    is_demo_data INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (recipe_id) REFERENCES recipes(recipe_id) ON DELETE SET NULL
);

-- ============================================
-- 标准食材字典
-- ============================================
CREATE TABLE IF NOT EXISTS ingredient_dict (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    standard_name TEXT NOT NULL,
    aliases TEXT DEFAULT '',
    item_id TEXT DEFAULT '',
    FOREIGN KEY (item_id) REFERENCES items(item_id) ON DELETE SET NULL
);

-- ============================================
-- 创建索引
-- ============================================
CREATE INDEX IF NOT EXISTS idx_items_category ON items(category);
CREATE INDEX IF NOT EXISTS idx_items_active ON items(is_active);
CREATE INDEX IF NOT EXISTS idx_purchases_item ON purchase_batches(item_id);
CREATE INDEX IF NOT EXISTS idx_purchases_date ON purchase_batches(purchase_date);
CREATE INDEX IF NOT EXISTS idx_usage_item ON usage_records(item_id);
CREATE INDEX IF NOT EXISTS idx_usage_date ON usage_records(used_at);
CREATE INDEX IF NOT EXISTS idx_waste_item ON waste_records(item_id);
CREATE INDEX IF NOT EXISTS idx_waste_date ON waste_records(waste_date);
CREATE INDEX IF NOT EXISTS idx_return_item ON return_records(item_id);
CREATE INDEX IF NOT EXISTS idx_return_date ON return_records(return_date);
CREATE INDEX IF NOT EXISTS idx_opening_item ON opening_inventories(item_id);
CREATE INDEX IF NOT EXISTS idx_recipe_ing_recipe ON recipe_ingredients(recipe_id);
CREATE INDEX IF NOT EXISTS idx_recipe_ing_item ON recipe_ingredients(item_id);
CREATE INDEX IF NOT EXISTS idx_mealplan_date ON meal_plans(plan_date);
CREATE INDEX IF NOT EXISTS idx_usage_original_item ON usage_records(original_item_id);
CREATE INDEX IF NOT EXISTS idx_purchases_original_item ON purchase_batches(original_item_id);
CREATE INDEX IF NOT EXISTS idx_recipe_ing_original_item ON recipe_ingredients(original_item_id);
"""


def _create_snapshot_triggers(conn):
    """新业务写入时冻结物品身份与展示快照，历史更新不回写。"""
    tables = (
        'opening_inventories', 'purchase_batches', 'usage_records',
        'inventory_adjustments', 'waste_records', 'return_records',
    )
    for table in tables:
        conn.execute("""
            CREATE TRIGGER IF NOT EXISTS trg_%s_snapshot
            AFTER INSERT ON %s
            FOR EACH ROW
            WHEN NEW.item_id IS NOT NULL AND NEW.item_id <> ''
            BEGIN
                UPDATE %s SET
                    original_item_id = COALESCE(NULLIF(NEW.original_item_id, ''), NEW.item_id),
                    item_name = COALESCE(
                        NULLIF(NEW.item_name, ''),
                        (SELECT name FROM items WHERE item_id = NEW.item_id), ''),
                    item_category = COALESCE(
                        NULLIF(NEW.item_category, ''),
                        (SELECT category FROM items WHERE item_id = NEW.item_id), ''),
                    unit = COALESCE(
                        NULLIF(NEW.unit, ''),
                        (SELECT unit FROM items WHERE item_id = NEW.item_id), '')
                WHERE rowid = NEW.rowid;
            END
        """ % (table, table, table))
    conn.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_recipe_ingredients_snapshot
        AFTER INSERT ON recipe_ingredients
        FOR EACH ROW
        WHEN NEW.item_id IS NOT NULL AND NEW.item_id <> ''
        BEGIN
            UPDATE recipe_ingredients SET
                original_item_id = COALESCE(NULLIF(NEW.original_item_id, ''), NEW.item_id),
                item_category = COALESCE(
                    NULLIF(NEW.item_category, ''),
                    (SELECT category FROM items WHERE item_id = NEW.item_id), '')
            WHERE rowid = NEW.rowid;
        END
    """)


class Database:
    """数据库管理类"""

    def __init__(self, db_path):
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        from app.migrations import migrate_legacy_schema, migrate_history_schema
        migrate_legacy_schema(db_path)
        migrate_history_schema(db_path)
        self._init_schema()

    def _init_schema(self):
        """初始化数据库表结构"""
        with self.get_conn() as conn:
            conn.executescript(SCHEMA_SQL)
            _create_snapshot_triggers(conn)

    def get_conn(self):
        """获取数据库连接（上下文管理器）"""
        class ConnCtx:
            def __init__(self_self, db):
                self_self.db = db
                self_self.conn = None
            def __enter__(self_self):
                _db_lock.acquire()
                self_self.conn = sqlite3.connect(self_self.db.db_path, timeout=30)
                self_self.conn.row_factory = sqlite3.Row
                self_self.conn.execute("PRAGMA foreign_keys = ON")
                return self_self.conn
            def __exit__(self_self, exc_type, exc_val, exc_tb):
                try:
                    if exc_type is None:
                        self_self.conn.commit()
                    else:
                        self_self.conn.rollback()
                finally:
                    self_self.conn.close()
                    _db_lock.release()
                return False
        return ConnCtx(self)

    def execute(self, sql, params=()):
        """执行SQL并返回游标"""
        with self.get_conn() as conn:
            return conn.execute(sql, params)

    def query(self, sql, params=()):
        """查询并返回所有行"""
        with self.get_conn() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [dict(row) for row in rows]

    def query_one(self, sql, params=()):
        """查询并返回一行"""
        with self.get_conn() as conn:
            row = conn.execute(sql, params).fetchone()
            return dict(row) if row else None

    def backup(self, backup_path):
        """备份数据库"""
        with self.get_conn() as conn:
            with sqlite3.connect(backup_path) as backup_conn:
                conn.backup(backup_conn)
        return backup_path

    def restore(self, backup_path):
        """从备份恢复"""
        if not os.path.exists(backup_path):
            raise FileNotFoundError(f"备份文件不存在: {backup_path}")
        with self.get_conn() as conn:
            conn.executescript("SELECT 1")  # 确保连接有效
        # 直接复制文件
        import shutil
        shutil.copy2(backup_path, self.db_path)
        return True
