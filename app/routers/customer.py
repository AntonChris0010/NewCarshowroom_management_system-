from fastapi import APIRouter, Depends, Request, Form, status
from typing import Optional
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from datetime import date, datetime
from app.database import get_db
from app.models import Car, BookCar, TestDriveBooking, Feedback, User
from app.auth import get_current_user
import random, string

router = APIRouter(prefix="/customer", tags=["customer"])
templates = Jinja2Templates(directory="app/templates")


def customer_guard(request: Request):
    user = get_current_user(request)
    if user["user_role"] != "customer":
        raise Exception("Access denied")
    return user


def generate_txn_id():
    """Generate a realistic-looking transaction ID"""
    return "TXN" + "".join(random.choices(string.digits, k=12))


def calc_emi(principal: float, months: int, annual_rate: float) -> float:
    """Standard EMI formula: P * r * (1+r)^n / ((1+r)^n - 1)"""
    if annual_rate == 0:
        return round(principal / months, 2)
    r = annual_rate / 12 / 100
    emi = principal * r * (1 + r) ** months / ((1 + r) ** months - 1)
    return round(emi, 2)


# EMI plans offered
EMI_PLANS = {
    6:  {"rate": 0.0,  "label": "6 months — 0% interest (No-cost EMI)"},
    12: {"rate": 9.5,  "label": "12 months — 9.5% p.a."},
    24: {"rate": 10.5, "label": "24 months — 10.5% p.a."},
    36: {"rate": 11.5, "label": "36 months — 11.5% p.a."},
}


@router.get("", response_class=HTMLResponse)
async def customer_dashboard(request: Request, db: Session = Depends(get_db)):
    user = customer_guard(request)
    cars = db.query(Car).filter(Car.availability_status == "Yes").all()
    orders = db.query(BookCar).filter(BookCar.username == user["username"]).all()
    test_drives = (
        db.query(TestDriveBooking)
        .filter(TestDriveBooking.user_id == user["user_id"])
        .join(Car).all()
    )
    feedbacks = db.query(Feedback).join(User).order_by(Feedback.feedback_date.desc()).limit(10).all()

    return templates.TemplateResponse("customer/dashboard.html", {
        "request": request,
        "user": user,
        "cars": cars,
        "orders": orders,
        "test_drives": test_drives,
        "feedbacks": feedbacks,
    })


@router.get("/payment/{car_id}", response_class=HTMLResponse)
async def payment_page(car_id: int, request: Request, db: Session = Depends(get_db)):
    user = customer_guard(request)
    car = db.query(Car).filter(Car.car_id == car_id, Car.availability_status == "Yes").first()
    if not car:
        return RedirectResponse("/customer?error=car_not_found", status_code=302)

    # Build EMI preview data
    emi_options = []
    for months, plan in EMI_PLANS.items():
        monthly = calc_emi(car.price, months, plan["rate"])
        total = round(monthly * months, 2)
        emi_options.append({
            "months": months,
            "rate": plan["rate"],
            "label": plan["label"],
            "monthly": monthly,
            "total": total,
            "extra": round(total - car.price, 2),
        })

    return templates.TemplateResponse("customer/payment.html", {
        "request": request,
        "user": user,
        "car": car,
        "emi_options": emi_options,
    })


@router.post("/payment/process")
async def process_payment(
    request: Request,
    car_id: int = Form(...),
    payment_method: str = Form(...),         # debit_card | credit_card | emi
    card_number: str = Form(...),
    card_holder: str = Form(...),
    card_expiry: str = Form(...),
    card_cvv: str = Form(...),
    card_bank: str = Form(""),
    emi_months: Optional[str] = Form(None),  # comes as '' when not EMI
    db: Session = Depends(get_db)
):
    user = customer_guard(request)
    car = db.query(Car).filter(Car.car_id == car_id, Car.availability_status == "Yes").first()
    if not car:
        return RedirectResponse("/customer?error=car_not_found", status_code=302)

    # Parse emi_months — empty string when debit/credit card selected
    emi_months_int: Optional[int] = None
    if emi_months and emi_months.strip().isdigit():
        emi_months_int = int(emi_months.strip())

    # ── Simulate validation ────────────────────────────────────────────
    errors = []
    clean_number = card_number.replace(" ", "").replace("-", "")

    if len(clean_number) != 16 or not clean_number.isdigit():
        errors.append("Card number must be exactly 16 digits.")
    if len(card_holder.strip()) < 3:
        errors.append("Please enter the cardholder name.")
    if not card_cvv.strip().isdigit() or len(card_cvv.strip()) != 3:
        errors.append("CVV must be exactly 3 digits.")
    if not card_expiry or len(card_expiry) < 5:
        errors.append("Please enter a valid expiry date.")
    else:
        try:
            exp_month, exp_year = card_expiry.split("/")
            exp_year_full = 2000 + int(exp_year.strip())
            exp_month_int = int(exp_month.strip())
            now = datetime.utcnow()
            if exp_year_full < now.year or (exp_year_full == now.year and exp_month_int < now.month):
                errors.append("Your card has expired.")
        except Exception:
            errors.append("Expiry format should be MM/YY.")

    if payment_method == "emi" and not emi_months_int:
        errors.append("Please select an EMI plan.")

    if errors:
        # Re-render payment page with errors
        emi_options = []
        for months, plan in EMI_PLANS.items():
            monthly = calc_emi(car.price, months, plan["rate"])
            total = round(monthly * months, 2)
            emi_options.append({
                "months": months, "rate": plan["rate"], "label": plan["label"],
                "monthly": monthly, "total": total, "extra": round(total - car.price, 2),
            })
        return templates.TemplateResponse("customer/payment.html", {
            "request": request, "user": user, "car": car,
            "emi_options": emi_options, "errors": errors,
            "prefill": {
                "payment_method": payment_method,
                "card_holder": card_holder,
                "card_expiry": card_expiry,
                "card_bank": card_bank,
                "emi_months": emi_months_int,
            }
        })

    # ── Simulate processing delay + occasional failure (5% chance) ────
    # In a real system this calls a payment gateway
    import random
    if random.random() < 0.05:  # 5% simulated failure
        emi_options = []
        for months, plan in EMI_PLANS.items():
            monthly = calc_emi(car.price, months, plan["rate"])
            total = round(monthly * months, 2)
            emi_options.append({
                "months": months, "rate": plan["rate"], "label": plan["label"],
                "monthly": monthly, "total": total, "extra": round(total - car.price, 2),
            })
        return templates.TemplateResponse("customer/payment.html", {
            "request": request, "user": user, "car": car, "emi_options": emi_options,
            "errors": ["Payment declined by bank. Please try again or use a different card."],
            "prefill": {"payment_method": payment_method, "card_holder": card_holder,
                        "card_expiry": card_expiry, "card_bank": card_bank, "emi_months": emi_months_int}
        })

    # ── Calculate EMI if selected ──────────────────────────────────────
    emi_monthly = None
    emi_rate = None
    if payment_method == "emi" and emi_months_int:
        plan = EMI_PLANS.get(emi_months_int, {"rate": 10.5})
        emi_rate = plan["rate"]
        emi_monthly = calc_emi(car.price, emi_months_int, emi_rate)

    # ── Create booking record ──────────────────────────────────────────
    booking = BookCar(
        car_name=car.car_name,
        model=car.model,
        price=car.price,
        username=user["username"],
        payment_method=payment_method,
        payment_status="paid",
        paid_at=datetime.utcnow(),
        card_last4=clean_number[-4:],
        card_holder=card_holder.strip().upper(),
        card_bank=card_bank.strip() or "Unknown Bank",
        emi_months=emi_months_int if payment_method == "emi" else None,
        emi_monthly=emi_monthly,
        emi_interest_rate=emi_rate,
        transaction_id=generate_txn_id(),
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)

    return templates.TemplateResponse("customer/payment_success.html", {
        "request": request,
        "user": user,
        "car": car,
        "booking": booking,
    })


@router.post("/book-car")
async def book_car_redirect(
    request: Request,
    car_id: int = Form(...),
    db: Session = Depends(get_db)
):
    """Redirect from dashboard book button to payment page"""
    customer_guard(request)
    return RedirectResponse(f"/customer/payment/{car_id}", status_code=302)


@router.post("/book-test-drive")
async def book_test_drive(
    request: Request,
    car_id: int = Form(...),
    booking_date: date = Form(...),
    db: Session = Depends(get_db)
):
    user = customer_guard(request)
    if booking_date < date.today():
        return RedirectResponse("/customer?error=past_date", status_code=302)

    td = TestDriveBooking(
        user_id=user["user_id"],
        car_id=car_id,
        booking_date=booking_date,
        status="Pending"
    )
    db.add(td)
    db.commit()
    return RedirectResponse("/customer?success=test_drive_booked", status_code=302)


@router.post("/feedback")
async def submit_feedback(
    request: Request,
    rating: int = Form(...),
    comments: str = Form(...),
    db: Session = Depends(get_db)
):
    user = customer_guard(request)
    fb = Feedback(user_id=user["user_id"], rating=rating, comments=comments)
    db.add(fb)
    db.commit()
    return RedirectResponse("/customer?success=feedback_sent", status_code=302)
