from app.db import Database
from config import MAIN_DB
db = Database(MAIN_DB)
row = db.query_one("SELECT COUNT(*) as cnt FROM purchase_batches WHERE expiry_date != ''")
print(f'有保质期的购买批次: {row["cnt"]}')
sample = db.query("SELECT item_name, purchase_date, expiry_date FROM purchase_batches WHERE expiry_date != '' LIMIT 3")
for s in sample:
    print(f'  {s["item_name"]}: 购于{s["purchase_date"]}, 到期{s["expiry_date"]}')
