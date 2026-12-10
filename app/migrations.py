"""存量数据库迁移：清理废弃字段并补齐历史物品快照。"""
import os
import sqlite3
from datetime import datetime

LEGACY_COLUMNS = {
    'items': [
        'default_purchase_quantity', 'reference_unit_price', 'min_stock',
        'safety_days', 'production_date', 'expiry_date',
    ],
    'opening_inventories': ['estimated_cost'],
    'purchase_batches': ['unit_price', 'total_cost', 'discount'],
    'waste_records': ['estimated_cost'],
    'return_records': ['refund_amount'],
}

_migrated_paths = set()
_history_migrated_paths = set()

SNAPSHOT_COLUMNS = {
    'original_item_id': "TEXT DEFAULT ''",
    'item_category': "TEXT DEFAULT ''",
}

HISTORY_REBUILD_SQL = {
    'opening_inventories': """
        CREATE TABLE opening_inventories (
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
        )
    """,
    'purchase_batches': """
        CREATE TABLE purchase_batches (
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
        )
    """,
    'usage_records': """
        CREATE TABLE usage_records (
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
        )
    """,
    'inventory_adjustments': """
        CREATE TABLE inventory_adjustments (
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
        )
    """,
    'waste_records': """
        CREATE TABLE waste_records (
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
        )
    """,
    'return_records': """
        CREATE TABLE return_records (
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
        )
    """,
}

HISTORY_TABLES = list(HISTORY_REBUILD_SQL) + ['recipe_ingredients']


def _table_columns(conn, table):
    return [r[1] for r in conn.execute('PRAGMA table_info("%s")' % table)]


def _table_names(conn):
    return {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}


def _backup(conn, db_path, backup_dir, label):
    if backup_dir is None:
        backup_dir = os.path.join(os.path.dirname(db_path), 'backups')
    os.makedirs(backup_dir, exist_ok=True)
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    backup_path = os.path.join(
        backup_dir, 'family_stock_before_%s_%s.db' % (label, stamp))
    dest = sqlite3.connect(backup_path)
    try:
        conn.backup(dest)
    finally:
        dest.close()
    return backup_path


def _check_integrity(conn):
    integrity = conn.execute('PRAGMA integrity_check').fetchone()[0]
    if integrity != 'ok':
        raise RuntimeError('迁移后完整性检查失败: %s' % integrity)
    fk_issues = conn.execute('PRAGMA foreign_key_check').fetchall()
    if fk_issues:
        raise RuntimeError('迁移后外键校验失败: %s' % (fk_issues[:5],))


def migrate_legacy_schema(db_path, backup_dir=None):
    """执行幂等的旧字段清理，保留全部记录。"""
    db_path = os.path.abspath(db_path)
    if db_path in _migrated_paths:
        return {'migrated': False, 'reason': 'already checked'}
    _migrated_paths.add(db_path)
    if not os.path.exists(db_path):
        return {'migrated': False, 'reason': 'new database'}

    conn = sqlite3.connect(db_path, timeout=30)
    try:
        tables = _table_names(conn)
        pending = {}
        for table, cols in LEGACY_COLUMNS.items():
            if table not in tables:
                continue
            existing = _table_columns(conn, table)
            drop = [c for c in cols if c in existing]
            if drop:
                pending[table] = drop
        if not pending:
            return {'migrated': False, 'reason': 'schema already clean'}
        if sqlite3.sqlite_version_info < (3, 35, 0):
            raise RuntimeError('当前 SQLite 版本不支持 DROP COLUMN')

        backup_path = _backup(conn, db_path, backup_dir, 'migration')
        before_counts = {
            t: conn.execute('SELECT COUNT(*) FROM "%s"' % t).fetchone()[0]
            for t in pending
        }
        conn.execute('PRAGMA foreign_keys = OFF')
        conn.execute('BEGIN IMMEDIATE')
        try:
            for table, cols in pending.items():
                for col in cols:
                    conn.execute('ALTER TABLE "%s" DROP COLUMN "%s"' % (table, col))
                count = conn.execute('SELECT COUNT(*) FROM "%s"' % table).fetchone()[0]
                if count != before_counts[table]:
                    raise RuntimeError('迁移前后行数不一致: %s' % table)
            _check_integrity(conn)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        return {
            'migrated': True,
            'backup': backup_path,
            'tables': {t: {'dropped': cols, 'rows': before_counts[t]}
                       for t, cols in pending.items()},
        }
    finally:
        conn.close()


def _needs_history_rebuild(conn, table):
    if table not in HISTORY_REBUILD_SQL:
        return False
    columns = {r[1]: r for r in conn.execute('PRAGMA table_info("%s")' % table)}
    if columns.get('item_id') and columns['item_id'][3]:
        return True
    for fk in conn.execute('PRAGMA foreign_key_list("%s")' % table):
        if fk[2] == 'items' and fk[3] == 'item_id' and fk[6].upper() != 'SET NULL':
            return True
    return False


def _backfill_snapshots(conn, table):
    conn.execute("""
        UPDATE "%s" SET original_item_id =
            COALESCE(NULLIF(original_item_id, ''), NULLIF(item_id, ''), '')
    """ % table)
    conn.execute("""
        UPDATE "%s" SET item_category = COALESCE(
            NULLIF(item_category, ''),
            (SELECT i.category FROM items i WHERE i.item_id = "%s".item_id),
            '')
    """ % (table, table))
    if table == 'recipe_ingredients':
        return
    conn.execute("""
        UPDATE "%s" SET item_name = COALESCE(
            NULLIF(item_name, ''),
            (SELECT i.name FROM items i WHERE i.item_id = "%s".item_id),
            '')
    """ % (table, table))
    conn.execute("""
        UPDATE "%s" SET unit = COALESCE(
            NULLIF(unit, ''),
            (SELECT i.unit FROM items i WHERE i.item_id = "%s".item_id),
            '')
    """ % (table, table))


def migrate_history_schema(db_path, backup_dir=None):
    """为历史表补充稳定快照，并将物品外键改为 ON DELETE SET NULL。"""
    db_path = os.path.abspath(db_path)
    if db_path in _history_migrated_paths:
        return {'migrated': False, 'reason': 'already checked'}
    _history_migrated_paths.add(db_path)
    if not os.path.exists(db_path):
        return {'migrated': False, 'reason': 'new database'}

    conn = sqlite3.connect(db_path, timeout=30)
    try:
        tables = _table_names(conn)
        present = [t for t in HISTORY_TABLES if t in tables]
        rebuild = [t for t in present if _needs_history_rebuild(conn, t)]
        add_columns = {}
        for table in present:
            existing = _table_columns(conn, table)
            missing = dict(SNAPSHOT_COLUMNS)
            if table == 'inventory_adjustments':
                missing['unit'] = "TEXT DEFAULT ''"
            missing = {c: ddl for c, ddl in missing.items() if c not in existing}
            if missing:
                add_columns[table] = missing
        if not rebuild and not add_columns:
            return {'migrated': False, 'reason': 'history schema already current'}

        before_counts = {
            t: conn.execute('SELECT COUNT(*) FROM "%s"' % t).fetchone()[0]
            for t in present
        }
        backup_path = _backup(conn, db_path, backup_dir, 'history_snapshot_auto')
        conn.execute('PRAGMA foreign_keys = OFF')
        conn.execute('BEGIN IMMEDIATE')
        try:
            for table in present:
                if table in rebuild:
                    legacy = '_history_old_' + table
                    conn.execute('ALTER TABLE "%s" RENAME TO "%s"' % (table, legacy))
                    conn.execute(HISTORY_REBUILD_SQL[table])
                    old_cols = _table_columns(conn, legacy)
                    new_cols = _table_columns(conn, table)
                    copied = [c for c in new_cols if c in old_cols]
                    col_sql = ', '.join('"%s"' % c for c in copied)
                    conn.execute(
                        'INSERT INTO "%s" (%s) SELECT %s FROM "%s"'
                        % (table, col_sql, col_sql, legacy))
                    conn.execute('DROP TABLE "%s"' % legacy)
                elif table in add_columns:
                    for col, ddl in add_columns[table].items():
                        conn.execute('ALTER TABLE "%s" ADD COLUMN "%s" %s'
                                     % (table, col, ddl))
                _backfill_snapshots(conn, table)
                count = conn.execute('SELECT COUNT(*) FROM "%s"' % table).fetchone()[0]
                if count != before_counts[table]:
                    raise RuntimeError('历史快照迁移前后行数不一致: %s (%d -> %d)'
                                       % (table, before_counts[table], count))
            _check_integrity(conn)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        return {
            'migrated': True,
            'backup': backup_path,
            'rebuilt': rebuild,
            'snapshot_columns': add_columns,
            'counts': before_counts,
        }
    finally:
        conn.close()
