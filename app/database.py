import logging
import os
from datetime import date, datetime, timedelta

from dotenv import load_dotenv
from sqlalchemy import (
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    create_engine,
    func,
)
from sqlalchemy.orm import declarative_base, relationship, Session

load_dotenv()

logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./expenses.db",
)

if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False},
    )
else:
    engine = create_engine(DATABASE_URL)

Base = declarative_base()

CATEGORIES = [
    "Groceries",
    "Food & Dining",
    "Transport",
    "Utilities",
    "Shopping",
    "Health",
    "Entertainment",
    "Education",
    "Rent",
    "Other",
]


class User(Base):
    """User ORM model."""

    __tablename__ = "users"

    id = Column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    phone = Column(
        String,
        unique=True,
        nullable=False,
        index=True,
    )

    budget = Column(
        Float,
        nullable=True,
    )

    currency = Column(
        String,
        default="Rs",
        nullable=False,
    )

    created = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )

    expenses = relationship(
        "Expense",
        back_populates="user",
        cascade="all, delete",
    )


class Expense(Base):
    """Expense ORM model."""

    __tablename__ = "expenses"

    id = Column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
    )

    amount = Column(
        Float,
        nullable=False,
    )

    category = Column(
        String,
        nullable=False,
    )

    description = Column(
        String,
        nullable=True,
    )

    expense_date = Column(
        Date,
        default=date.today,
        nullable=False,
    )

    created = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )

    user = relationship(
        "User",
        back_populates="expenses",
    )


def init_db():
    """Create database tables."""
    Base.metadata.create_all(engine)


def get_db():
    """Return a new database session."""
    return Session(engine)


def get_or_create_user(db, phone: str):
    """Get existing user or create new."""
    user = db.query(User).filter(User.phone == phone).first()

    if user:
        return user

    user = User(phone=phone)

    db.add(user)
    db.commit()
    db.refresh(user)

    logger.info("Created user %s", phone)

    return user


def save_expense(
    db,
    user,
    amount: float,
    category: str,
    description: str,
    expense_date: date,
):
    """Save expense."""
    expense = Expense(
        user_id=user.id,
        amount=amount,
        category=category,
        description=description,
        expense_date=expense_date,
    )

    db.add(expense)
    db.commit()
    db.refresh(expense)

    logger.info("Saved expense for %s", user.phone)

    return expense


def get_monthly_expenses(
    db,
    user,
    year: int,
    month: int,
):
    """Return monthly expenses."""
    return (
        db.query(Expense)
        .filter(Expense.user_id == user.id)
        .filter(
            func.strftime(
                "%Y",
                Expense.expense_date,
            ) == str(year)
        )
        .filter(
            func.strftime(
                "%m",
                Expense.expense_date,
            ) == f"{month:02d}"
        )
        .order_by(Expense.expense_date.desc())
        .all()
    )


def get_today_expenses(db, user):
    """Return today's expenses."""
    return (
        db.query(Expense)
        .filter(Expense.user_id == user.id)
        .filter(Expense.expense_date == date.today())
        .order_by(Expense.created.desc())
        .all()
    )


def get_week_expenses(db, user):
    """Return current week expenses."""
    today = date.today()

    start_of_week = today - timedelta(
        days=today.weekday()
    )

    return (
        db.query(Expense)
        .filter(Expense.user_id == user.id)
        .filter(Expense.expense_date >= start_of_week)
        .filter(Expense.expense_date <= today)
        .order_by(Expense.expense_date.desc())
        .all()
    )


def delete_last_expense(db, user):
    """Delete latest expense."""
    expense = (
        db.query(Expense)
        .filter(Expense.user_id == user.id)
        .order_by(Expense.created.desc())
        .first()
    )

    if not expense:
        return False

    db.delete(expense)
    db.commit()

    logger.info(
        "Deleted latest expense for %s",
        user.phone,
    )

    return True


def set_user_budget(
    db,
    user,
    amount: float,
):
    """Set user budget."""
    user.budget = amount

    db.commit()

    logger.info(
        "Updated budget for %s",
        user.phone,
    )


def get_all_users(db):
    """Return all users."""
    return db.query(User).all()