from __future__ import annotations

import os
from datetime import date, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

# Use in-memory DB for tests
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from app.database import (
    Base,
    CATEGORIES,
    Expense,
    User,
    delete_last_expense,
    get_all_users,
    get_monthly_expenses,
    get_or_create_user,
    get_today_expenses,
    get_week_expenses,
    save_expense,
    set_user_budget,
)


@pytest.fixture()
def db():
    """Fresh in-memory DB session."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )

    Base.metadata.create_all(engine)

    session = Session(engine)

    yield session

    session.close()
    Base.metadata.drop_all(engine)


@pytest.fixture()
def user(db):
    """Create test user."""
    return get_or_create_user(db, "923001234567")


@pytest.fixture()
def expense(db, user):
    """Create test expense."""
    return save_expense(
        db,
        user,
        1200.0,
        "Groceries",
        "groceries",
        date.today(),
    )


# ─────────────────────────────────────────────────────────────
# CATEGORIES
# ─────────────────────────────────────────────────────────────

def test_categories_is_list_of_strings():
    assert isinstance(CATEGORIES, list)
    assert all(isinstance(c, str) for c in CATEGORIES)
    assert "Groceries" in CATEGORIES
    assert "Other" in CATEGORIES
    assert len(CATEGORIES) == 10


# ─────────────────────────────────────────────────────────────
# get_or_create_user
# ─────────────────────────────────────────────────────────────

def test_create_user_new(db):
    user = get_or_create_user(db, "923001234567")

    assert user.id is not None
    assert user.phone == "923001234567"
    assert user.currency == "Rs"
    assert user.budget is None


def test_get_existing_user(db):
    u1 = get_or_create_user(db, "923001234567")
    u2 = get_or_create_user(db, "923001234567")

    assert u1.id == u2.id


def test_two_different_users(db):
    u1 = get_or_create_user(db, "923001111111")
    u2 = get_or_create_user(db, "923002222222")

    assert u1.id != u2.id


# ─────────────────────────────────────────────────────────────
# save_expense
# ─────────────────────────────────────────────────────────────

def test_save_expense_returns_expense(db, user):
    expense = save_expense(
        db,
        user,
        500.0,
        "Food & Dining",
        "lunch",
        date.today(),
    )

    assert expense.id is not None
    assert expense.amount == 500.0
    assert expense.category == "Food & Dining"
    assert expense.description == "lunch"
    assert expense.user_id == user.id


def test_save_expense_persists(db, user):
    save_expense(
        db,
        user,
        800.0,
        "Transport",
        "petrol",
        date.today(),
    )

    expenses = (
        db.query(Expense)
        .filter(Expense.user_id == user.id)
        .all()
    )

    assert len(expenses) == 1
    assert expenses[0].amount == 800.0


def test_save_expense_with_past_date(db, user):
    yesterday = date.today() - timedelta(days=1)

    expense = save_expense(
        db,
        user,
        300.0,
        "Groceries",
        "sabzi",
        yesterday,
    )

    assert expense.expense_date == yesterday


# ─────────────────────────────────────────────────────────────
# get_monthly_expenses
# ─────────────────────────────────────────────────────────────

def test_get_monthly_expenses_current_month(db, user):
    today = date.today()

    save_expense(db, user, 100.0, "Groceries", "test", today)
    save_expense(db, user, 200.0, "Transport", "test", today)

    result = get_monthly_expenses(
        db,
        user,
        today.year,
        today.month,
    )

    assert len(result) == 2


def test_get_monthly_expenses_excludes_other_months(db, user):
    today = date.today()
    old = date(2020, 1, 15)

    save_expense(db, user, 100.0, "Groceries", "old", old)
    save_expense(db, user, 200.0, "Transport", "now", today)

    result = get_monthly_expenses(
        db,
        user,
        today.year,
        today.month,
    )

    assert len(result) == 1
    assert result[0].description == "now"


def test_get_monthly_expenses_empty(db, user):
    result = get_monthly_expenses(db, user, 2020, 1)

    assert result == []


def test_get_monthly_expenses_ordered_desc(db, user):
    today = date.today()
    yesterday = today - timedelta(days=1)

    save_expense(db, user, 100.0, "Groceries", "first", yesterday)
    save_expense(db, user, 200.0, "Transport", "second", today)

    result = get_monthly_expenses(
        db,
        user,
        today.year,
        today.month,
    )

    assert result[0].expense_date >= result[-1].expense_date


# ─────────────────────────────────────────────────────────────
# get_today_expenses
# ─────────────────────────────────────────────────────────────

def test_get_today_expenses(db, user):
    today = date.today()
    yesterday = today - timedelta(days=1)

    save_expense(db, user, 100.0, "Groceries", "today", today)
    save_expense(db, user, 200.0, "Transport", "yesterday", yesterday)

    result = get_today_expenses(db, user)

    assert len(result) == 1
    assert result[0].description == "today"


def test_get_today_expenses_empty(db, user):
    result = get_today_expenses(db, user)

    assert result == []


# ─────────────────────────────────────────────────────────────
# get_week_expenses
# ─────────────────────────────────────────────────────────────

def test_get_week_expenses_includes_today(db, user):
    save_expense(
        db,
        user,
        500.0,
        "Groceries",
        "today",
        date.today(),
    )

    result = get_week_expenses(db, user)

    assert len(result) >= 1


def test_get_week_expenses_excludes_last_week(db, user):
    today = date.today()

    start_of_week = today - timedelta(days=today.weekday())
    last_week = start_of_week - timedelta(days=1)

    save_expense(
        db,
        user,
        100.0,
        "Groceries",
        "last week",
        last_week,
    )

    save_expense(
        db,
        user,
        200.0,
        "Transport",
        "this week",
        today,
    )

    result = get_week_expenses(db, user)

    descriptions = [e.description for e in result]

    assert "this week" in descriptions
    assert "last week" not in descriptions


# ─────────────────────────────────────────────────────────────
# delete_last_expense
# ─────────────────────────────────────────────────────────────

def test_delete_last_expense_true(db, user):
    save_expense(db, user, 100.0, "Groceries", "first", date.today())
    save_expense(db, user, 200.0, "Transport", "second", date.today())

    result = delete_last_expense(db, user)

    assert result is True

    remaining = (
        db.query(Expense)
        .filter(Expense.user_id == user.id)
        .all()
    )

    assert len(remaining) == 1


def test_delete_last_expense_false_when_empty(db, user):
    result = delete_last_expense(db, user)

    assert result is False


def test_delete_last_expense_removes_most_recent(db, user):
    e1 = save_expense(
        db,
        user,
        100.0,
        "Groceries",
        "older",
        date.today(),
    )

    save_expense(
        db,
        user,
        200.0,
        "Transport",
        "newer",
        date.today(),
    )

    delete_last_expense(db, user)

    remaining = (
        db.query(Expense)
        .filter(Expense.user_id == user.id)
        .all()
    )

    assert len(remaining) == 1
    assert remaining[0].id == e1.id


# ─────────────────────────────────────────────────────────────
# set_user_budget
# ─────────────────────────────────────────────────────────────

def test_set_user_budget(db, user):
    set_user_budget(db, user, 20000.0)

    db.refresh(user)

    assert user.budget == 20000.0


def test_set_user_budget_update(db, user):
    set_user_budget(db, user, 10000.0)
    set_user_budget(db, user, 25000.0)

    db.refresh(user)

    assert user.budget == 25000.0


# ─────────────────────────────────────────────────────────────
# get_all_users
# ─────────────────────────────────────────────────────────────

def test_get_all_users(db):
    get_or_create_user(db, "923001111111")
    get_or_create_user(db, "923002222222")
    get_or_create_user(db, "923003333333")

    users = get_all_users(db)

    assert len(users) == 3


def test_get_all_users_empty(db):
    users = get_all_users(db)

    assert users == []