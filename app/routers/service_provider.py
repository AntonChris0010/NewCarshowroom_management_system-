from fastapi import APIRouter, Depends, Request, Form, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
import os, uuid, shutil
from app.database import get_db
from app.models import Car, CarRequest, BookCar, TestDriveBooking, User
from app.auth import get_current_user

router = APIRouter(prefix="/service-provider", tags=["service_provider"])
templates = Jinja2Templates(directory="app/templates")

UPLOAD_DIR = "app/static/car_images"
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


def sp_guard(request: Request):
    user = get_current_user(request)
    if user["user_role"] != "service_provider":
        raise Exception("Access denied")
    return user


async def save_image(file: UploadFile) -> str | None:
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
    return filename


@router.get("", response_class=HTMLResponse)
async def sp_dashboard(request: Request, db: Session = Depends(get_db)):
    user = sp_guard(request)
    cars = db.query(Car).all()
    booked_cars = db.query(BookCar).join(User, BookCar.username == User.username).all()
    test_drives = db.query(TestDriveBooking).join(User).join(Car).all()
    my_requests = db.query(CarRequest).filter(
        CarRequest.requested_by == user["username"]
    ).order_by(CarRequest.requested_at.desc()).all()

    return templates.TemplateResponse("service_provider/dashboard.html", {
        "request": request,
        "user": user,
        "cars": cars,
        "booked_cars": booked_cars,
        "test_drives": test_drives,
        "my_requests": my_requests,
    })


@router.post("/request-car")
async def request_car(
    request: Request,
    car_name: str = Form(...),
    car_model: str = Form(...),
    car_price: float = Form(...),
    car_image: UploadFile = File(None),
    db: Session = Depends(get_db)
):
    user = sp_guard(request)
    filename = await save_image(car_image)
    car_req = CarRequest(
        car_name=car_name,
        model=car_model,
        price=car_price,
        requested_by=user["username"],
        request_status="Pending",
        image_filename=filename
    )
    db.add(car_req)
    db.commit()
    return RedirectResponse("/service-provider?success=request_submitted", status_code=302)
