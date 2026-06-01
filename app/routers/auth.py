from fastapi import APIRouter, Depends, Request, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User
from app.auth import hash_password, verify_password, create_access_token

router = APIRouter(tags=["auth"])
templates = Jinja2Templates(directory="app/templates")


@router.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})


@router.post("/login")
async def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    user_type: str = Form(...),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(
        User.username == username,
        User.user_role == user_type
    ).first()

    if not user or not verify_password(password, user.password):
        return templates.TemplateResponse("login.html", {
            "request": request,
            "error": "Invalid username, password, or role."
        })

    token = create_access_token({
        "user_id": user.user_id,
        "username": user.username,
        "fullname": user.fullname,
        "user_role": user.user_role
    })

    redirect_map = {
        "customer": "/customer",
        "service_provider": "/service-provider",
        "admin": "/admin"
    }
    response = RedirectResponse(redirect_map[user.user_role], status_code=302)
    response.set_cookie("access_token", token, httponly=True, max_age=28800)
    return response


@router.get("/signup", response_class=HTMLResponse)
async def signup_page(request: Request, role: str = "customer"):
    return templates.TemplateResponse("signup.html", {"request": request, "role": role})


@router.post("/signup")
async def signup(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    fullname: str = Form(...),
    email: str = Form(...),
    phone_number: str = Form(...),
    user_type: str = Form(...),
    db: Session = Depends(get_db)
):
    # Block admin self-registration (must be created by existing admin)
    if user_type == "admin":
        return templates.TemplateResponse("signup.html", {
            "request": request, "role": user_type,
            "error": "Admin accounts must be created by an existing admin."
        })

    existing = db.query(User).filter(User.username == username).first()
    if existing:
        return templates.TemplateResponse("signup.html", {
            "request": request, "role": user_type,
            "error": "Username already taken."
        })

    user = User(
        username=username,
        password=hash_password(password),
        fullname=fullname,
        email=email,
        phone_number=phone_number,
        user_role=user_type
    )
    db.add(user)
    db.commit()
    return templates.TemplateResponse("login.html", {
        "request": request,
        "success": "Account created! Please login."
    })


@router.get("/logout")
async def logout():
    response = RedirectResponse("/login", status_code=302)
    response.delete_cookie("access_token")
    return response


@router.post("/change-password")
async def change_password(
    request: Request,
    current_password: str = Form(...),
    new_password: str = Form(...),
    db: Session = Depends(get_db)
):
    from app.auth import get_current_user
    user_data = get_current_user(request)
    user = db.query(User).filter(User.user_id == user_data["user_id"]).first()

    if not verify_password(current_password, user.password):
        # redirect back with error based on role
        role_map = {"customer": "/customer", "admin": "/admin", "service_provider": "/service-provider"}
        return RedirectResponse(
            f"{role_map[user.user_role]}?error=wrong_password", status_code=302
        )

    user.password = hash_password(new_password)
    db.commit()
    response = RedirectResponse("/logout", status_code=302)
    return response
