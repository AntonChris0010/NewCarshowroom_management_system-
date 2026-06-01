from sqlalchemy import Column, Integer, String, Float, Date, DateTime, Text, Enum, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base


class User(Base):
    """Matches original 'user' table exactly, adds password hashing"""
    __tablename__ = "user"

    user_id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(100), unique=True, nullable=False)
    password = Column(String(255), nullable=False)  # now stores bcrypt hash
    fullname = Column(String(100), nullable=False)
    email = Column(String(100))
    phone_number = Column(String(20))
    user_role = Column(Enum("customer", "service_provider", "admin"), nullable=False)

    # Relationships
    bookings = relationship("BookCar", back_populates="user", foreign_keys="BookCar.username", primaryjoin="User.username == BookCar.username")
    test_drives = relationship("TestDriveBooking", back_populates="user")
    feedbacks = relationship("Feedback", back_populates="user")
    chat_sessions = relationship("ChatSession", back_populates="user")


class Car(Base):
    """Matches original 'cars' table exactly"""
    __tablename__ = "cars"

    car_id = Column(Integer, primary_key=True, autoincrement=True)
    car_name = Column(String(100), nullable=False)
    model = Column(String(100), nullable=False)
    price = Column(Float, nullable=False)
    availability_status = Column(Enum("Yes", "No"), default="Yes")
    image_filename = Column(String(255), nullable=True)  # stored in static/car_images/

    # Relationships
    test_drives = relationship("TestDriveBooking", back_populates="car")


class BookCar(Base):
    """Matches original bookcar table with realistic payment tracking"""
    __tablename__ = "bookcar"

    id = Column(Integer, primary_key=True, autoincrement=True)
    car_name = Column(String(100), nullable=False)
    model = Column(String(100), nullable=False)
    price = Column(Float, nullable=False)
    username = Column(String(100), ForeignKey("user.username"), nullable=False)
    booked_at = Column(DateTime, default=datetime.utcnow)

    # Payment details
    payment_method = Column(Enum("debit_card", "credit_card", "emi"), nullable=True)
    payment_status = Column(Enum("pending", "paid", "failed"), default="pending")
    paid_at = Column(DateTime, nullable=True)

    # Card details (masked, last 4 only stored)
    card_last4 = Column(String(4), nullable=True)
    card_holder = Column(String(100), nullable=True)
    card_bank = Column(String(50), nullable=True)

    # EMI details
    emi_months = Column(Integer, nullable=True)   # 6, 12, 24, 36
    emi_monthly = Column(Float, nullable=True)    # amount per month
    emi_interest_rate = Column(Float, nullable=True)  # annual %

    # Transaction reference
    transaction_id = Column(String(20), nullable=True)

    user = relationship("User", back_populates="bookings", foreign_keys=[username])


class CarRequest(Base):
    """Matches original 'car_requests' table exactly"""
    __tablename__ = "car_requests"

    request_id = Column(Integer, primary_key=True, autoincrement=True)
    car_name = Column(String(100), nullable=False)
    model = Column(String(100), nullable=False)
    price = Column(Float, nullable=False)
    requested_by = Column(String(100), ForeignKey("user.username"))
    request_status = Column(Enum("Pending", "Approved", "Rejected"), default="Pending")
    requested_at = Column(DateTime, default=datetime.utcnow)
    image_filename = Column(String(255), nullable=True)  # uploaded by service provider


class TestDriveBooking(Base):
    """Matches original 'test_drive_bookings' table exactly"""
    __tablename__ = "test_drive_bookings"

    booking_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user.user_id"), nullable=False)
    car_id = Column(Integer, ForeignKey("cars.car_id"), nullable=False)
    booking_date = Column(Date, nullable=False)
    status = Column(Enum("Pending", "Completed"), default="Pending")

    user = relationship("User", back_populates="test_drives")
    car = relationship("Car", back_populates="test_drives")


class Feedback(Base):
    """Matches original 'feedback' table exactly"""
    __tablename__ = "feedback"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user.user_id"), nullable=False)
    rating = Column(Integer, nullable=False)  # 1-5
    comments = Column(Text)
    feedback_date = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="feedbacks")


# ── New tables for chatbot ──────────────────────────────────────────────────

class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_token = Column(String(100), unique=True, nullable=False)
    user_id = Column(Integer, ForeignKey("user.user_id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="chat_sessions")
    messages = relationship("ChatMessage", back_populates="session", order_by="ChatMessage.created_at")
    lead = relationship("CustomerLead", back_populates="session", uselist=False)


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("chat_sessions.id"), nullable=False)
    role = Column(Enum("user", "assistant"), nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("ChatSession", back_populates="messages")


class CustomerLead(Base):
    """Chatbot-collected leads — shown on admin dashboard"""
    __tablename__ = "customer_leads"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("chat_sessions.id"), nullable=False)
    name = Column(String(100))
    phone = Column(String(20))
    email = Column(String(100))
    budget = Column(Float, nullable=True)
    preferred_brand = Column(String(100))
    preferred_fuel = Column(String(50))
    notes = Column(Text)
    status = Column(Enum("new", "contacted", "converted", "lost"), default="new")
    created_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("ChatSession", back_populates="lead")
