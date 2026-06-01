"""
One-time migration: adds image_filename column to cars and car_requests tables.
Run this ONCE from your carshowroom/ folder:
    python add_image_columns.py
"""
import sqlite3, os

DB_PATH = "carshowroom.db"

if not os.path.exists(DB_PATH):
    print(f"❌ Database not found at {DB_PATH}")
    print("   Make sure you run this from the carshowroom/ folder.")
    exit(1)

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

# Check and add to 'cars' table
cur.execute("PRAGMA table_info(cars)")
cars_cols = [row[1] for row in cur.fetchall()]
if "image_filename" not in cars_cols:
    cur.execute("ALTER TABLE cars ADD COLUMN image_filename TEXT")
    print("✅ Added image_filename to cars table")
else:
    print("ℹ️  cars.image_filename already exists — skipped")

# Check and add to 'car_requests' table
cur.execute("PRAGMA table_info(car_requests)")
req_cols = [row[1] for row in cur.fetchall()]
if "image_filename" not in req_cols:
    cur.execute("ALTER TABLE car_requests ADD COLUMN image_filename TEXT")
    print("✅ Added image_filename to car_requests table")
else:
    print("ℹ️  car_requests.image_filename already exists — skipped")

# Check and add payment fields to 'bookcar' if missing (from earlier update)
cur.execute("PRAGMA table_info(bookcar)")
book_cols = [row[1] for row in cur.fetchall()]
new_book_cols = {
    "payment_method": "TEXT",
    "card_last4":     "TEXT",
    "card_holder":    "TEXT",
    "card_bank":      "TEXT",
    "emi_months":     "INTEGER",
    "emi_monthly":    "REAL",
    "emi_interest_rate": "REAL",
    "transaction_id": "TEXT",
    "paid_at":        "DATETIME",
}
for col, col_type in new_book_cols.items():
    if col not in book_cols:
        cur.execute(f"ALTER TABLE bookcar ADD COLUMN {col} {col_type}")
        print(f"✅ Added {col} to bookcar table")

conn.commit()
conn.close()

print("\n🎉 Migration complete! Restart uvicorn and everything should work.")
