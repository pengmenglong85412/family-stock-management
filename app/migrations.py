"""存量数据库迁移

按新需求删除已废弃的字段：
- 价格/金额：items.reference_unit_price、purchase_batches.unit_price/total_cost/discount、
  opening_inventories.estimated_cost、waste_records.estimated_cost、return_records.refund_amount
- 安全库存：items.min_stock、items.safety_days
- 物品级保质期与默认购买量：items.production_date/expiry_date/default_purchase_quantity
  （保质期改由 purchase_batches 批次维护）

迁移过程：
1. 自动备份原数据库到 data/backups/
2. 事务内逐列 DROP COLUMN
3. 校验迁移前后行数、integrity_check、foreign_key_check
4. 任一步失败则回滚，原数据库保持不变
"""
import os
import shutil
import sqlite3
from datetime import datetime

LEGACY_COLUMNS = {
    'items': [
        'default_purchase_quantity',
        'reference_unit_price',
        'min_stock',
        'safety_days',
        'production_date',
        'expiry_date',
    ],
    'opening_inventories': ['estimated_cost'],
    'purchase_batches': ['unit_price', 'total_cost', 'discount'],
    'waste_records': ['estimated_cost'],
    'return_records': ['refund_amount'],
}

_migrated_paths = set()


def _table_columns(conn, table):
    return [r[1] for r in conn.execute('PRAGMA table_info("%s")' % table)]


def migrate_legacy_schema(db_path, backup_dir=None):
    """执行幂等的旧库迁移，返回迁移结果说明。"""
    db_path = os.path.abspath(db_path)
    if db_path in _migrated_paths:
        return {'migrated': False, 'reason': 'already checked'}
    _migrated_paths.add(db_path)

    if not os.path.exists(db_path):
        return {'migrated': False, 'reason': 'new database'}

    conn = sqlite3.connect(db_path, timeout=30)
    try:
        tables = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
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
            raise RuntimeError(
                '当前 SQLite 版本 %s 不支持 DROP COLUMN，请升级到 3.35 以上'
                % sqlite3.sqlite_version)

        # 备份
        if backup_dir is None:
            backup_dir = os.path.join(os.path.dirname(db_path), 'backups')
        os.makedirs(backup_dir, exist_ok=True)
        stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_path = os.path.join(backup_dir, 'family_stock_before_migration_%s.db' % stamp)
        shutil.copy2(db_path, backup_path)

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
            conn.commit()
        except Exception:
            conn.rollback()
            raise

        after_counts = {
            t: conn.execute('SELECT COUNT(*) FROM "%s"' % t).fetchone()[0]
            for t in pending
        }
        if before_counts != after_counts:
            raise RuntimeError('迁移前后行数不一致: %s -> %s'
                               % (before_counts, after_counts))

        integrity = conn.execute('PRAGMA integrity_check').fetchone()[0]
        if integrity != 'ok':
            raise RuntimeError('迁移后完整性检查失败: %s' % integrity)

        fk_issues = conn.execute('PRAGMA foreign_key_check').fetchall()
        if fk_issues:
            raise RuntimeError('迁移后外键校验失败: %s' % (fk_issues[:5],))

        return {
            'migrated': True,
            'backup': backup_path,
            'tables': {t: {'dropped': cols, 'rows': after_counts[t]}
                       for t, cols in pending.items()},
        }
    finally:
        conn.close()
