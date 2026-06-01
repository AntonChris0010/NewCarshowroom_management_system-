from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv()

from app.database import engine
from app import models
from app.routers import auth, customer, admin, service_provider, chatbot

# Create all tables
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Car Showroom Management System", version="2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="app/static"), name="static")

# Register routers
app.include_router(auth.router)
app.include_router(customer.router)
app.include_router(admin.router)
app.include_router(service_provider.router)
app.include_router(chatbot.router)


@app.exception_handler(Exception)
async def redirect_on_auth_error(request: Request, exc: Exception):
    if "Access denied" in str(exc):
        return RedirectResponse("/login", status_code=302)
    raise exc
