#!/usr/bin/env python3
"""
MySQL → SQLite Migration Script
================================
Run this BEFORE starting FastAPI to migrate your existing MySQL data.

Usage:
    pip install mysql-connector-python
    python migrate_mysql_to_sqlite.py

Make sure your MySQL server (port 3307) is running with the 'cars' database.
"""

import sqlite3
import sys
from datetime import datetime

# ── Try importing MySQL connector ──────────────────────────────────────────
try:
    import mysql.connector
except ImportError:
    print("❌ mysql-connector-python not installed.")
    print("   Run: pip install mysql-connector-python")
    sys.exit(1)

# ── Config ─────────────────────────────────────────────────────────────────
MYSQL_CONFIG = {
    "host": "localhost",
    "port": 3307,
    "user": "root",
    "password": "windows",      # ← change if different
    "database": "cars",
    "auth_plugin": "mysql_native_password"
}

SQLITE_PATH = "./carshowroom.db"


def connect_mysql():
    try:
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        print("✅ Connected to MySQL")
        return conn
    except Exception as e:
        print(f"❌ MySQL connection failed: {e}")
        sys.exit(1)


def init_sqlite(path: str):
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    cur = conn.cursor()

    # Create all tables matching SQLAlchemy models
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS user (
        user_id   INTEGER PRIMARY KEY AUTOINCREMENT,
        username  TEXT UNIQUE NOT NULL,
        password  TEXT NOT NULL,
        fullname  TEXT NOT NULL,
        email     TEXT,
        phone_number TEXT,
        user_role TEXT CHECK(user_role IN ('customer','service_provider','admin')) NOT NULL
    );

    CREATE TABLE IF NOT EXISTS cars (
        car_id              INTEGER PRIMARY KEY AUTOINCREMENT,
        car_name            TEXT NOT NULL,
        model               TEXT NOT NULL,
        price               REAL NOT NULL,
        availability_status TEXT CHECK(availability_status IN ('Yes','No')) DEFAULT 'Yes'
    );

    CREATE TABLE IF NOT EXISTS bookcar (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        car_name         TEXT NOT NULL,
        model            TEXT NOT NULL,
        price            REAL NOT NULL,
        username         TEXT NOT NULL REFERENCES user(username),
        booked_at        DATETIME DEFAULT CURRENT_TIMESTAMP,
        payment_method   TEXT CHECK(payment_method IN ('debit_card','credit_card','emi')),
        payment_status   TEXT CHECK(payment_status IN ('pending','paid','failed')) DEFAULT 'pending',
        paid_at          DATETIME,
        card_last4       TEXT,
        card_holder      TEXT,
        card_bank        TEXT,
        emi_months       INTEGER,
        emi_monthly      REAL,
        emi_interest_rate REAL,
        transaction_id   TEXT
    );

    CREATE TABLE IF NOT EXISTS car_requests (
        request_id     INTEGER PRIMARY KEY AUTOINCREMENT,
        car_name       TEXT NOT NULL,
        model          TEXT NOT NULL,
        price          REAL NOT NULL,
        requested_by   TEXT REFERENCES user(username),
        request_status TEXT CHECK(request_status IN ('Pending','Approved','Rejected')) DEFAULT 'Pending',
        requested_at   DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS test_drive_bookings (
        booking_id   INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id      INTEGER NOT NULL REFERENCES user(user_id),
        car_id       INTEGER NOT NULL REFERENCES cars(car_id),
        booking_date DATE NOT NULL,
        status       TEXT CHECK(status IN ('Pending','Completed')) DEFAULT 'Pending'
    );

    CREATE TABLE IF NOT EXISTS feedback (
        id            INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id       INTEGER NOT NULL REFERENCES user(user_id),
        rating        INTEGER NOT NULL,
        comments      TEXT,
        feedback_date DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS chat_sessions (
        id            INTEGER PRIMARY KEY AUTOINCREMENT,
        session_token TEXT UNIQUE NOT NULL,
        user_id       INTEGER REFERENCES user(user_id),
        created_at    DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS chat_messages (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id INTEGER NOT NULL REFERENCES chat_sessions(id),
        role       TEXT CHECK(role IN ('user','assistant')) NOT NULL,
        content    TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS customer_leads (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id      INTEGER NOT NULL REFERENCES chat_sessions(id),
        name            TEXT,
        phone           TEXT,
        email           TEXT,
        budget          REAL,
        preferred_brand TEXT,
        preferred_fuel  TEXT,
        notes           TEXT,
        status          TEXT CHECK(status IN ('new','contacted','converted','lost')) DEFAULT 'new',
        created_at      DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)
    conn.commit()
    print("✅ SQLite schema created")
    return conn


def migrate_users(mysql_cur, sqlite_conn):
    """Migrate users — passwords need hashing since MySQL stored plain text."""
    import bcrypt

    mysql_cur.execute("SELECT user_id, username, password, fullname, email, phone_number, user_role FROM user")
    rows = mysql_cur.fetchall()

    migrated = 0
    for row in rows:
        user_id, username, plain_password, fullname, email, phone, role = row
        # bcrypt requires bytes; truncate to 72 bytes (bcrypt hard limit)
        pw_bytes = plain_password.encode("utf-8")[:72]
        hashed = bcrypt.hashpw(pw_bytes, bcrypt.gensalt()).decode("utf-8")
        try:
            sqlite_conn.execute(
                "INSERT OR IGNORE INTO user (user_id, username, password, fullname, email, phone_number, user_role) VALUES (?,?,?,?,?,?,?)",
                (user_id, username, hashed, fullname, email, phone, role)
            )
            migrated += 1
        except Exception as e:
            print(f"   ⚠️  Skipped user '{username}': {e}")

    sqlite_conn.commit()
    print(f"✅ Users migrated: {migrated}/{len(rows)}")


def migrate_cars(mysql_cur, sqlite_conn):
    mysql_cur.execute("SELECT car_id, car_name, model, price, availability_status FROM cars")
    rows = mysql_cur.fetchall()
    for row in rows:
        car_id, car_name, model, price, availability_status = row
        sqlite_conn.execute(
            "INSERT OR IGNORE INTO cars (car_id, car_name, model, price, availability_status) VALUES (?,?,?,?,?)",
            (car_id, car_name, model, float(price), availability_status)
        )
    sqlite_conn.commit()
    print(f"✅ Cars migrated: {len(rows)}")


def migrate_bookcar(mysql_cur, sqlite_conn):
    try:
        mysql_cur.execute("SELECT car_name, model, price, username FROM bookcar")
        rows = mysql_cur.fetchall()
        for row in rows:
            car_name, model, price, username = row
            sqlite_conn.execute(
                "INSERT INTO bookcar (car_name, model, price, username, payment_status) VALUES (?,?,?,?,'paid')",
                (car_name, model, float(price), username)
            )
        sqlite_conn.commit()
        print(f"✅ BookCar records migrated: {len(rows)}")
    except Exception as e:
        print(f"⚠️  BookCar migration skipped: {e}")


def migrate_car_requests(mysql_cur, sqlite_conn):
    try:
        mysql_cur.execute("SELECT request_id, car_name, model, price, requested_by, request_status FROM car_requests")
        rows = mysql_cur.fetchall()
        for row in rows:
            request_id, car_name, model, price, requested_by, request_status = row
            sqlite_conn.execute(
                "INSERT OR IGNORE INTO car_requests (request_id, car_name, model, price, requested_by, request_status) VALUES (?,?,?,?,?,?)",
                (request_id, car_name, model, float(price), requested_by, request_status)
            )
        sqlite_conn.commit()
        print(f"✅ Car requests migrated: {len(rows)}")
    except Exception as e:
        print(f"⚠️  Car requests migration skipped: {e}")


def migrate_test_drives(mysql_cur, sqlite_conn):
    try:
        mysql_cur.execute("SELECT booking_id, user_id, car_id, booking_date, status FROM test_drive_bookings")
        rows = mysql_cur.fetchall()
        for row in rows:
            booking_id, user_id, car_id, booking_date, status = row
            sqlite_conn.execute(
                "INSERT OR IGNORE INTO test_drive_bookings (booking_id, user_id, car_id, booking_date, status) VALUES (?,?,?,?,?)",
                (booking_id, user_id, car_id, str(booking_date), status)
            )
        sqlite_conn.commit()
        print(f"✅ Test drives migrated: {len(rows)}")
    except Exception as e:
        print(f"⚠️  Test drives migration skipped: {e}")


def migrate_feedback(mysql_cur, sqlite_conn):
    try:
        mysql_cur.execute("SELECT user_id, rating, comments, feedback_date FROM feedback")
        rows = mysql_cur.fetchall()
        for row in rows:
            user_id, rating, comments, feedback_date = row
            sqlite_conn.execute(
                "INSERT INTO feedback (user_id, rating, comments, feedback_date) VALUES (?,?,?,?)",
                (user_id, rating, comments, str(feedback_date))
            )
        sqlite_conn.commit()
        print(f"✅ Feedback migrated: {len(rows)}")
    except Exception as e:
        print(f"⚠️  Feedback migration skipped: {e}")


def main():
    print("\n🚗 AutoShowroom — MySQL → SQLite Migration")
    print("=" * 45)

    mysql_conn = connect_mysql()
    mysql_cur = mysql_conn.cursor()
    sqlite_conn = init_sqlite(SQLITE_PATH)

    migrate_users(mysql_cur, sqlite_conn)
    migrate_cars(mysql_cur, sqlite_conn)
    migrate_bookcar(mysql_cur, sqlite_conn)
    migrate_car_requests(mysql_cur, sqlite_conn)
    migrate_test_drives(mysql_cur, sqlite_conn)
    migrate_feedback(mysql_cur, sqlite_conn)

    mysql_conn.close()
    sqlite_conn.close()

    print("\n✅ Migration complete!")
    print(f"   SQLite database saved to: {SQLITE_PATH}")
    print("\n📝 IMPORTANT: Passwords were hashed during migration.")
    print("   Users can login with their ORIGINAL passwords — they now go through bcrypt.")
    print("\n🚀 Next steps:")
    print("   1. Copy .env.example → .env and fill in your API keys")
    print("   2. Run: uvicorn app.main:app --reload")
    print("   3. Visit: http://localhost:8000\n")


if __name__ == "__main__":
    main()
