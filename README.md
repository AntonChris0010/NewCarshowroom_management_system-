# Car Showroom Management System

> A modern, full-stack car showroom platform built with **FastAPI + SQLite + OpenAI** — migrated from a legacy JSP + MySQL project. Features role-based dashboards, a realistic payment module, and an AI-powered chatbot sales assistant.

---

## Screenshots

### Landing Page
<!-- Add screenshot: screenshots/landing.png -->
![Landing Page](screenshots/LandingPage.png)

### Login Page
<!-- Add screenshot: screenshots/login.png -->
![Login](screenshots/LoginPage.png)

### Customer Dashboard
<!-- Add screenshot: screenshots/customer_dashboard.png -->
![Customer Dashboard](screenshots/CustomerDashboard.png)

### Payment Page
<!-- Add screenshot: screenshots/payment.png -->
![Payment](screenshots/PaymentPage.png)

### Payment Success
<!-- Add screenshot: screenshots/payment_success.png -->
![Payment Success](screenshots/PaymentSuccess.png)

### Admin Dashboard
<!-- Add screenshot: screenshots/admin_dashboard.png -->
![Admin Dashboard](screenshots/AdminDashboard.png)

### AutoBot Chatbot
<!-- Add screenshot: screenshots/chatbot.png -->
![Chatbot](screenshots/AiChatbot.png)

### Service Provider Dashboard
<!-- Add screenshot: screenshots/service_provider.png -->
![Service Provider](screenshots/ServiceProviderDashboard.png)

---

## Features

| Feature | Description |
|---|---|
| Secure Auth | bcrypt hashed passwords, JWT cookie sessions, role-based access |
| Car Inventory | Admin can add, update, delete cars and upload car photos |
| Realistic Payment | Debit card, Credit card, and EMI options with live card preview |
| AI Chatbot | OpenAI-powered AutoBot collects leads and suggests cars |
| Test Drives | Customers book test drives; admin/provider manage status |
| Car Requests | Service providers request new cars; admin approves or rejects |
| Feedback | Customers rate and review their showroom experience |
| Admin Leads | Chatbot-collected customer leads visible in admin dashboard |
| Car Photos | Image upload for cars by admin and service providers |
| Multi-language Bot | AutoBot responds in English, Malayalam, or Hindi |

---

## User Roles

| Role | Access |
|---|---|
| **Customer** | Browse cars, make payments, book test drives, chat with AutoBot, submit feedback |
| **Service Provider** | View inventory, request car additions, view test drives and bookings |
| **Admin** | Full control — manage cars, approve requests, view bookings, manage chatbot leads |

---

## Project Structure

```
carshowroom/
app/
main.py # FastAPI app entry point
database.py # SQLAlchemy engine + session
models.py # All DB models
auth.py # bcrypt hashing, JWT tokens
routers/
auth.py # Login, signup, logout, change password
customer.py # Browse cars, payment, test drive, feedback
admin.py # Car management, requests, leads
service_provider.py # Request car additions, view data
chatbot.py # OpenAI AutoBot endpoint
templates/
base.html # Shared layout + chatbot widget
index.html # Landing page
login.html
signup.html
customer/
dashboard.html
payment.html
payment_success.html
admin/
dashboard.html
service_provider/
dashboard.html
static/
car_images/ # Uploaded car photos
migrate_mysql_to_sqlite.py # One-time migration from MySQL
add_image_columns.py # Run once to add image columns to existing DB
seed_data.py # Sample data for quick testing
alembic.ini
alembic/env.py
requirements.txt
.env.example
```

---

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Set up environment variables

```bash
cp .env.example .env
```

Edit `.env` and fill in your keys:

```env
SECRET_KEY=your-secret-key-here
DATABASE_URL=sqlite:///./carshowroom.db
OPENAI_API_KEY=sk-...your-openai-key...
```

### 3a. Migrate from existing MySQL database

```bash
pip install mysql-connector-python
python migrate_mysql_to_sqlite.py
```

> If you already have a `carshowroom.db` and just added image support, run:
> ```bash
> python add_image_columns.py
> ```

### 3b. OR seed with sample data for testing

```bash
python seed_data.py
```

Sample credentials:

| Role | Username | Password |
|---|---|---|
| Admin | `admin1` | `admin123` |
| Customer | `customer1` | `customer123` |
| Service Provider | `provider1` | `provider123` |

### 4. Run the server

```bash
python -m uvicorn app.main:app --reload
```

### 5. Open in browser

| URL | Description |
|---|---|
| http://localhost:8000 | Main app |
| http://localhost:8000/docs | Auto-generated API docs |
| http://localhost:8000/admin | Admin dashboard |

---

## Payment Module

The payment module is a **realistic dummy payment system** — no external gateway required.

**Supported methods:**
- **Debit Card** — instant full payment
- **Credit Card** — same flow with different card style
- **EMI** — 4 plans with real EMI formula calculation

| EMI Plan | Interest Rate |
|---|---|
| 6 months | 0% (No-cost EMI) |
| 12 months | 9.5% p.a. |
| 24 months | 10.5% p.a. |
| 36 months | 11.5% p.a. |

**Features:**
- Live card preview updates as you type
- Auto-detects card network (VISA / Mastercard / RuPay / Amex)
- Bank quick-select (SBI, HDFC, ICICI, Axis, Kotak, etc.)
- Expiry date validation (blocks past dates and invalid months)
- CVV limited to 3 digits
- 3-second processing animation with step messages
- Success page with transaction ID, masked card, and confetti animation
- 5% simulated bank decline rate for realistic testing

---

## AutoBot — AI Chatbot Setup

1. Get an API key from https://platform.openai.com
2. Add to `.env`:
```
OPENAI_API_KEY=sk-...
```
3. The chatbot uses `gpt-4o-mini` (fast and cost-effective)
4. AutoBot appears as a floating widget on all customer pages

**Capabilities:**
- Greets customers and understands their car requirements
- Recommends cars from live inventory only (never makes up models)
- Collects customer name, phone, budget, and fuel preferences
- Saves collected info as a **lead** visible in Admin → Chatbot Leads
- Answers questions about EMI, test drives, insurance, and features
- Responds in **English, Malayalam, or Hindi** based on the customer

---

## Database Schema

### Original tables (preserved from MySQL)

| Table | Columns |
|---|---|
| `user` | user_id, username, password *(bcrypt hashed)*, fullname, email, phone_number, user_role |
| `cars` | car_id, car_name, model, price, availability_status, image_filename |
| `bookcar` | id, car_name, model, price, username, payment_method, payment_status, card_last4, card_holder, card_bank, emi_months, emi_monthly, transaction_id |
| `car_requests` | request_id, car_name, model, price, requested_by, request_status, image_filename |
| `test_drive_bookings` | booking_id, user_id, car_id, booking_date, status |
| `feedback` | id, user_id, rating, comments, feedback_date |

### New tables (added for chatbot)

| Table | Purpose |
|---|---|
| `chat_sessions` | Tracks each chatbot conversation |
| `chat_messages` | Stores full message history per session |
| `customer_leads` | Leads collected by AutoBot — shown in admin dashboard |

---

## Security Improvements Over Original JSP Project

| Original JSP | This Project |
|---|---|
| Passwords stored in plain text | bcrypt hashed passwords |
| Raw SQL string concatenation | SQLAlchemy ORM (no SQL injection) |
| JSP session variables | JWT httponly cookie sessions |
| Fake card fields (never submitted) | Realistic dummy payment with full validation |
| No role separation on routes | Role-based guards on every route |
| Single `query.jsp` handling all logic | Modular FastAPI routers |

---

## Key Commands

```bash
# Run development server
python -m uvicorn app.main:app --reload

# Run on a different port
python -m uvicorn app.main:app --reload --port 8080

# Add missing columns to existing database
python add_image_columns.py

# Reseed sample data
python seed_data.py

# Create a new Alembic migration after model changes
alembic revision --autogenerate -m "describe your change"
alembic upgrade head
```

---

## How to Add Screenshots

1. Create a `screenshots/` folder inside `carshowroom/`
2. Take screenshots of each page and save them with these names:
- `landing.png`
- `login.png`
- `customer_dashboard.png`
- `payment.png`
- `payment_success.png`
- `admin_dashboard.png`
- `chatbot.png`
- `service_provider.png`
3. The images will automatically appear in this README on GitHub

---

## ‍ Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.13, FastAPI |
| Database | SQLite + SQLAlchemy ORM |
| Auth | bcrypt + python-jose (JWT) |
| Frontend | Jinja2 templates + vanilla CSS/JS |
| AI Chatbot | OpenAI GPT-4o-mini |
| Migrations | Alembic |
| Server | Uvicorn (ASGI) |

---

## License

This project was developed as part of an academic submission. All rights reserved © 2025.