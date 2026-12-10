"""物品生命周期：单个与批量彻底删除共用同一事务规则。"""


class ItemLifecycleService:
    HISTORY_TABLES = (
        'opening_inventories',
        'purchase_batches',
        'usage_records',
        'inventory_adjustments',
        'waste_records',
        'return_records',
        'recipe_ingredients',
    )

    @staticmethod
    def normalize_ids(item_ids):
        """去重并保持用户选择顺序，避免同一物品被重复处理。"""
        return list(dict.fromkeys(str(item_id).strip() for item_id in (item_ids or [])
                                  if str(item_id).strip()))

    def _preview(self, conn, item_ids):
        ids = self.normalize_ids(item_ids)
        details = []
        for item_id in ids:
            item = conn.execute(
                "SELECT item_id, name FROM items WHERE item_id = ?", (item_id,)
            ).fetchone()
            if not item:
                details.append({'item_id': item_id, 'name': '', 'status': 'missing',
                                'history_count': 0})
                continue
            history_count = 0
            for table in self.HISTORY_TABLES:
                row = conn.execute(
                    "SELECT COUNT(*) AS cnt FROM %s WHERE item_id = ?" % table,
                    (item_id,),
                ).fetchone()
                history_count += row['cnt']
            details.append({
                'item_id': item_id,
                'name': item['name'],
                'status': 'processable',
                'history_count': history_count,
            })
        processable = [d for d in details if d['status'] == 'processable']
        return {
            'selected': len(ids),
            'processable': len(processable),
            'deletable': len(processable),
            'has_history': sum(1 for d in processable if d['history_count'] > 0),
            'missing': sum(1 for d in details if d['status'] == 'missing'),
            'details': details,
        }

    def preview(self, db, item_ids):
        with db.get_conn() as conn:
            return self._preview(conn, item_ids)

    @staticmethod
    def _fill_missing_snapshots(conn, item):
        """只补齐空快照，绝不覆盖历史发生时的名称、分类或单位。"""
        values = (item['item_id'], item['name'], item['category'], item['unit'])
        for table in ItemLifecycleService.HISTORY_TABLES:
            assignments = [
                "original_item_id = CASE WHEN original_item_id IS NULL "
                "OR TRIM(original_item_id) = '' THEN ? ELSE original_item_id END"
            ]
            params = [values[0]]
            if table != 'recipe_ingredients':
                assignments.extend([
                    "item_name = CASE WHEN item_name IS NULL OR TRIM(item_name) = '' "
                    "THEN ? ELSE item_name END",
                    "item_category = CASE WHEN item_category IS NULL OR TRIM(item_category) = '' "
                    "THEN ? ELSE item_category END",
                    "unit = CASE WHEN unit IS NULL OR TRIM(unit) = '' "
                    "THEN ? ELSE unit END",
                ])
                params.extend(values[1:])
            else:
                assignments.append(
                    "item_category = CASE WHEN item_category IS NULL OR TRIM(item_category) = '' "
                    "THEN ? ELSE item_category END"
                )
                params.append(values[2])
            params.append(item['item_id'])
            conn.execute(
                "UPDATE %s SET %s WHERE item_id = ?" % (table, ', '.join(assignments)),
                params,
            )

    def delete(self, db, item_ids):
        """同事务删除全部现存物品；任一异常由连接上下文整体回滚。"""
        ids = self.normalize_ids(item_ids)
        if not ids:
            raise ValueError('请先选择要删除的物品。')
        with db.get_conn() as conn:
            conn.execute('BEGIN IMMEDIATE')
            preview = self._preview(conn, ids)
            deleted_ids = []
            for detail in preview['details']:
                if detail['status'] != 'processable':
                    continue
                item_id = detail['item_id']
                item = conn.execute(
                    "SELECT item_id, name, category, unit FROM items WHERE item_id = ?",
                    (item_id,),
                ).fetchone()
                if not item:
                    raise RuntimeError('物品 %s 在删除前发生变化，请刷新后重试。' % item_id)
                self._fill_missing_snapshots(conn, item)
                cursor = conn.execute("DELETE FROM items WHERE item_id = ?", (item_id,))
                if cursor.rowcount != 1:
                    raise RuntimeError('物品 %s 删除失败，操作已回滚。' % item_id)
                deleted_ids.append(item_id)
            return {
                **preview,
                'deleted': len(deleted_ids),
                'deleted_ids': deleted_ids,
                'missing_ids': [d['item_id'] for d in preview['details']
                                if d['status'] == 'missing'],
            }
