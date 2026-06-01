#!/usr/bin/env python3
"""
Seed script — adds sample data so you can test without migrating from MySQL.
Run: python seed_data.py
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv()

import bcrypt
from app.database import engine, SessionLocal
from app import models


def make_hash(pw: str) -> str:
    return bcrypt.hashpw(pw.encode("utf-8")[:72], bcrypt.gensalt()).decode("utf-8")


def seed():
    models.Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    # Clear existing data
    for table in [models.Feedback, models.TestDriveBooking, models.BookCar,
                  models.CarRequest, models.Car, models.User]:
        db.query(table).delete()
    db.commit()

    # ── Users ─────────────────────────────────────────────────────────────
    users = [
        models.User(username="admin1",    password=make_hash("admin123"),    fullname="Admin User",          email="admin@showroom.com",  phone_number="9876543210", user_role="admin"),
        models.User(username="customer1", password=make_hash("customer123"), fullname="Rahul Menon",         email="rahul@gmail.com",     phone_number="9876500001", user_role="customer"),
        models.User(username="customer2", password=make_hash("customer123"), fullname="Priya Nair",          email="priya@gmail.com",     phone_number="9876500002", user_role="customer"),
        models.User(username="provider1", password=make_hash("provider123"), fullname="Speed Auto Services", email="speed@services.com",  phone_number="9876500003", user_role="service_provider"),
    ]
    for u in users:
        db.add(u)
    db.commit()
    print("✅ Users seeded")

    # ── Cars ──────────────────────────────────────────────────────────────
    cars = [
        models.Car(car_name="Toyota",  model="Camry 2024",    price=3500000, availability_status="Yes"),
        models.Car(car_name="Honda",   model="City 2024",     price=1500000, availability_status="Yes"),
        models.Car(car_name="Hyundai", model="Creta 2024",    price=1800000, availability_status="Yes"),
        models.Car(car_name="BMW",     model="3 Series 2024", price=5500000, availability_status="Yes"),
        models.Car(car_name="Maruti",  model="Swift 2024",    price=850000,  availability_status="Yes"),
        models.Car(car_name="Tata",    model="Nexon EV 2024", price=2200000, availability_status="Yes"),
        models.Car(car_name="Kia",     model="Seltos 2024",   price=1950000, availability_status="Yes"),
        models.Car(car_name="MG",      model="Hector 2024",   price=2100000, availability_status="No"),
    ]
    for c in cars:
        db.add(c)
    db.commit()
    print("✅ Cars seeded")

    # ── Car Request ───────────────────────────────────────────────────────
    db.add(models.CarRequest(car_name="Jeep", model="Compass 2024", price=2800000,
                             requested_by="provider1", request_status="Pending"))
    db.commit()
    print("✅ Car requests seeded")

    # ── Test Drives ───────────────────────────────────────────────────────
    from datetime import date
    c1 = db.query(models.User).filter_by(username="customer1").first()
    car1 = db.query(models.Car).first()
    db.add(models.TestDriveBooking(user_id=c1.user_id, car_id=car1.car_id,
                                   booking_date=date(2025, 5, 15), status="Completed"))
    db.add(models.TestDriveBooking(user_id=c1.user_id, car_id=car1.car_id + 1,
                                   booking_date=date(2025, 6, 20), status="Pending"))
    db.commit()
    print("✅ Test drives seeded")

    # ── Feedback ──────────────────────────────────────────────────────────
    db.add(models.Feedback(user_id=c1.user_id, rating=5,
                           comments="Amazing experience! Great car selection."))
    db.add(models.Feedback(user_id=c1.user_id, rating=4,
                           comments="The AutoBot chatbot was really helpful in choosing my car."))
    db.commit()
    print("✅ Feedback seeded")

    db.close()
    print("\n🎉 Seed complete! Login credentials:")
    print("   Admin:    admin1    / admin123")
    print("   Customer: customer1 / customer123")
    print("   Provider: provider1 / provider123")


if __name__ == "__main__":
    seed()
