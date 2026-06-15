from fastapi import APIRouter, Depends, Request, Form, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
import os, uuid, shutil
from app.database import get_db
from app.models import Car, CarRequest, BookCar, TestDriveBooking, User, CustomerLead
from app.auth import get_current_user

router = APIRouter(prefix="/admin", tags=["admin"])
templates = Jinja2Templates(directory="app/templates")

UPLOAD_DIR = "app/static/car_images"
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
MAX_SIZE_MB = 5


def admin_guard(request: Request):
    user = get_current_user(request)
    if user["user_role"] != "admin":
        raise Exception("Access denied")
    return user


async def save_image(file: UploadFile) -> str | None:
    """Save uploaded image, return filename or None if no file."""
    if not file or not file.filename:
        return None
    if file.content_type not in ALLOWED_TYPES:
        return None
    ext = file.filename.rsplit(".", 1)[-1].lower()
    filename = f"{uuid.uuid4().hex}.{ext}"
    path = os.path.join(UPLOAD_DIR, filename)
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    with open(path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    # Check size
    if os.path.getsize(path) > MAX_SIZE_MB * 1024 * 1024:
        os.remove(path)
        return None
    return filename


@router.get("", response_class=HTMLResponse)
async def admin_dashboard(request: Request, db: Session = Depends(get_db)):
    user = admin_guard(request)
    cars = db.query(Car).all()
    requests = db.query(CarRequest).filter(CarRequest.request_status == "Pending").all()
    test_drives = db.query(TestDriveBooking).join(User).join(Car).all()
    booked_cars = db.query(BookCar).join(User, BookCar.username == User.username).all()
    leads = db.query(CustomerLead).order_by(CustomerLead.created_at.desc()).all()

    return templates.TemplateResponse("admin/dashboard.html", {
        "request": request,
        "user": user,
        "cars": cars,
        "car_requests": requests,
        "test_drives": test_drives,
        "booked_cars": booked_cars,
        "leads": leads,
    })


@router.post("/cars/add")
async def add_car(
    request: Request,
    car_name: str = Form(...),
    model: str = Form(...),
    price: float = Form(...),
    availability_status: str = Form("Yes"),
    car_image: UploadFile = File(None),
    db: Session = Depends(get_db)
):
    admin_guard(request)
    filename = await save_image(car_image)
    car = Car(
        car_name=car_name,
        model=model,
        price=price,
        availability_status=availability_status,
        image_filename=filename
    )
    db.add(car)
    db.commit()
    return RedirectResponse("/admin", status_code=302)


@router.post("/cars/update-status")
async def update_car_status(
    request: Request,
    car_id: int = Form(...),
    availability_status: str = Form(...),
    db: Session = Depends(get_db)
):
    admin_guard(request)
    car = db.query(Car).filter(Car.car_id == car_id).first()
    if car:
        car.availability_status = availability_status
        db.commit()
    return RedirectResponse("/admin", status_code=302)


@router.post("/cars/update-image")
async def update_car_image(
    request: Request,
    car_id: int = Form(...),
    car_image: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    admin_guard(request)
    car = db.query(Car).filter(Car.car_id == car_id).first()
    if car:
        # Delete old image
        if car.image_filename:
            old_path = os.path.join(UPLOAD_DIR, car.image_filename)
            if os.path.exists(old_path):
                os.remove(old_path)
        filename = await save_image(car_image)
        if filename:
            car.image_filename = filename
            db.commit()
    return RedirectResponse("/admin", status_code=302)


@router.post("/cars/delete")
async def delete_car(
    request: Request,
    car_id: int = Form(...),
    db: Session = Depends(get_db)
):
    admin_guard(request)
    car = db.query(Car).filter(Car.car_id == car_id).first()
    if car:
        # Delete image file if exists
        if car.image_filename:
            img_path = os.path.join(UPLOAD_DIR, car.image_filename)
            if os.path.exists(img_path):
                os.remove(img_path)
        db.delete(car)
        db.commit()
    return RedirectResponse("/admin?tab=cars&deleted=1", status_code=302)


@router.post("/requests/handle")
async def handle_car_request(
    request: Request,
    request_id: int = Form(...),
    action: str = Form(...),
    db: Session = Depends(get_db)
):
    admin_guard(request)
    car_req = db.query(CarRequest).filter(CarRequest.request_id == request_id).first()
    if not car_req:
        return RedirectResponse("/admin", status_code=302)

    if action == "Approve":
        new_car = Car(
            car_name=car_req.car_name,
            model=car_req.model,
            price=car_req.price,
            availability_status="Yes",
            image_filename=car_req.image_filename  # carry over the image
        )
        db.add(new_car)
        car_req.request_status = "Approved"
    elif action == "Reject":
        car_req.request_status = "Rejected"

    db.commit()
    return RedirectResponse("/admin", status_code=302)


@router.post("/leads/update-status")
async def update_lead_status(
    request: Request,
    lead_id: int = Form(...),
    status: str = Form(...),
    db: Session = Depends(get_db)
):
    admin_guard(request)
    lead = db.query(CustomerLead).filter(CustomerLead.id == lead_id).first()
    if lead:
        lead.status = status
        db.commit()
    return RedirectResponse("/admin?tab=leads", status_code=302)


@router.post("/test-drives/update-status")
async def update_test_drive_status(
    request: Request,
    booking_id: int = Form(...),
    status: str = Form(...),
    db: Session = Depends(get_db)
):
    admin_guard(request)
    td = db.query(TestDriveBooking).filter(TestDriveBooking.booking_id == booking_id).first()
    if td:
        td.status = status
        db.commit()
    return RedirectResponse("/admin?tab=test_drives", status_code=302)
