from __future__ import annotations

from datetime import date, timedelta

from app.database import Expense
from app.reports import (
    CATEGORY_EMOJI,
    HELP_TEXT,
    format_expense_confirmation,
    format_monthly_report,
    format_today_summary,
    format_week_summary,
)


def make_expense(
    amount: float,
    category: str,
    description: str = "test",
    expense_date: date | None = None,
) -> Expense:
    """Create dummy expense."""

    expense = Expense()

    expense.amount = amount
    expense.category = category
    expense.description = description
    expense.expense_date = (
        expense_date or date.today()
    )

    return expense


# ─────────────────────────────────────────────
# CATEGORY_EMOJI
# ─────────────────────────────────────────────

def test_category_emoji_has_all_categories():
    from app.database import CATEGORIES

    for category in CATEGORIES:
        assert (
            category in CATEGORY_EMOJI
        ), f"Missing emoji for {category}"


def test_category_emoji_values_are_strings():
    for emoji in CATEGORY_EMOJI.values():
        assert isinstance(emoji, str)


# ─────────────────────────────────────────────
# HELP_TEXT
# ─────────────────────────────────────────────

def test_help_text_is_string():
    assert isinstance(HELP_TEXT, str)

    assert len(HELP_TEXT) > 100


def test_help_text_contains_key_commands():
    lower = HELP_TEXT.lower()

    assert "report" in lower
    assert "budget" in lower
    assert "undo" in lower
    assert "today" in lower


# ─────────────────────────────────────────────
# format_expense_confirmation
# ─────────────────────────────────────────────

def test_confirmation_basic():
    result = format_expense_confirmation(
        amount=1200.0,
        category="Groceries",
        description="groceries",
        expense_date=date.today(),
        monthly_total=4800.0,
        budget=None,
    )

    assert "✅" in result
    assert "Groceries" in result
    assert "1,200" in result
    assert "today" in result.lower()


def test_confirmation_shows_description():
    result = format_expense_confirmation(
        1200.0,
        "Groceries",
        "sabzi mandi",
        date.today(),
        1200.0,
        None,
    )

    assert "sabzi mandi" in result


def test_confirmation_past_date_shows_formatted():
    yesterday = (
        date.today() - timedelta(days=1)
    )

    result = format_expense_confirmation(
        500.0,
        "Transport",
        "petrol",
        yesterday,
        1000.0,
        None,
    )

    assert "today" not in result.lower()

    assert (
        str(yesterday.day) in result
        or yesterday.strftime("%b")
        in result
    )


def test_confirmation_budget_exceeded():
    result = format_expense_confirmation(
        5000.0,
        "Groceries",
        "test",
        date.today(),
        monthly_total=11000.0,
        budget=10000.0,
    )

    assert (
        "🚨" in result
        or "exceeded" in result.lower()
    )


def test_confirmation_budget_warning_80():
    result = format_expense_confirmation(
        500.0,
        "Groceries",
        "test",
        date.today(),
        monthly_total=8500.0,
        budget=10000.0,
    )

    assert (
        "⚠️" in result
        or "%" in result
    )


def test_confirmation_no_budget_no_warning():
    result = format_expense_confirmation(
        500.0,
        "Groceries",
        "test",
        date.today(),
        monthly_total=500.0,
        budget=None,
    )

    assert "🚨" not in result

    assert (
        "budget" not in result.lower()
    )


def test_confirmation_monthly_total_shown():
    result = format_expense_confirmation(
        300.0,
        "Transport",
        "bus",
        date.today(),
        monthly_total=2100.0,
        budget=None,
    )

    assert "2,100" in result


# ─────────────────────────────────────────────
# format_monthly_report
# ─────────────────────────────────────────────

def test_monthly_report_empty():
    result = format_monthly_report(
        [],
        2025,
        5,
        None,
    )

    assert "📭" in result
    assert "May 2025" in result


def test_monthly_report_has_total():
    expenses = [
        make_expense(
            1200.0,
            "Groceries",
        ),
        make_expense(
            800.0,
            "Transport",
        ),
        make_expense(
            500.0,
            "Food & Dining",
        ),
    ]

    result = format_monthly_report(
        expenses,
        2025,
        5,
        None,
    )

    assert "2,500" in result


def test_monthly_report_categories_present():
    expenses = [
        make_expense(
            1200.0,
            "Groceries",
        ),
        make_expense(
            800.0,
            "Transport",
        ),
    ]

    result = format_monthly_report(
        expenses,
        2025,
        5,
        None,
    )

    assert "Groceries" in result
    assert "Transport" in result


def test_monthly_report_sorted_by_amount_desc():
    expenses = [
        make_expense(
            200.0,
            "Transport",
        ),
        make_expense(
            1200.0,
            "Groceries",
        ),
        make_expense(
            500.0,
            "Food & Dining",
        ),
    ]

    result = format_monthly_report(
        expenses,
        2025,
        5,
        None,
    )

    groceries_pos = result.index(
        "Groceries"
    )

    transport_pos = result.index(
        "Transport"
    )

    assert groceries_pos < transport_pos


def test_monthly_report_percentage():
    expenses = [
        make_expense(
            1000.0,
            "Groceries",
        ),
        make_expense(
            1000.0,
            "Transport",
        ),
    ]

    result = format_monthly_report(
        expenses,
        2025,
        5,
        None,
    )

    assert "50%" in result


def test_monthly_report_vs_last_month_increase():
    expenses = [
        make_expense(
            12000.0,
            "Groceries",
        )
    ]

    result = format_monthly_report(
        expenses,
        2025,
        5,
        None,
        prev_total=10000.0,
    )

    assert "📈" in result
    assert "+20%" in result


def test_monthly_report_vs_last_month_decrease():
    expenses = [
        make_expense(
            8000.0,
            "Groceries",
        )
    ]

    result = format_monthly_report(
        expenses,
        2025,
        5,
        None,
        prev_total=10000.0,
    )

    assert "📉" in result


def test_monthly_report_transaction_count():
    expenses = [
        make_expense(
            100.0,
            "Groceries",
        )
        for _ in range(5)
    ]

    result = format_monthly_report(
        expenses,
        2025,
        5,
        None,
    )

    assert "5" in result


def test_monthly_report_budget_exceeded():
    expenses = [
        make_expense(
            12000.0,
            "Groceries",
        )
    ]

    result = format_monthly_report(
        expenses,
        2025,
        5,
        budget=10000.0,
    )

    assert "🚨" in result


# ─────────────────────────────────────────────
# format_today_summary
# ─────────────────────────────────────────────

def test_today_summary_empty():
    result = format_today_summary([])

    assert "📭" in result


def test_today_summary_shows_expenses():
    expenses = [
        make_expense(
            500.0,
            "Food & Dining",
            "lunch",
        ),
        make_expense(
            800.0,
            "Transport",
            "petrol",
        ),
    ]

    result = format_today_summary(
        expenses
    )

    assert (
        "lunch" in result
        or "Food" in result
    )

    assert (
        "petrol" in result
        or "Transport" in result
    )


def test_today_summary_total():
    expenses = [
        make_expense(
            500.0,
            "Food & Dining",
        ),
        make_expense(
            800.0,
            "Transport",
        ),
    ]

    result = format_today_summary(
        expenses
    )

    assert "1,300" in result


def test_today_summary_uses_description_if_available():
    expenses = [
        make_expense(
            500.0,
            "Food & Dining",
            "biryani",
        )
    ]

    result = format_today_summary(
        expenses
    )

    assert "biryani" in result


# ─────────────────────────────────────────────
# format_week_summary
# ─────────────────────────────────────────────

def test_week_summary_empty():
    result = format_week_summary([])

    assert "📭" in result


def test_week_summary_total():
    expenses = [
        make_expense(
            300.0,
            "Groceries",
            "test",
            date.today(),
        ),
        make_expense(
            200.0,
            "Transport",
            "test",
            date.today()
            - timedelta(days=1),
        ),
    ]

    result = format_week_summary(
        expenses
    )

    assert "500" in result


def test_week_summary_groups_by_day():
    today = date.today()

    yesterday = (
        today - timedelta(days=1)
    )

    expenses = [
        make_expense(
            300.0,
            "Groceries",
            "test",
            today,
        ),
        make_expense(
            200.0,
            "Transport",
            "test",
            yesterday,
        ),
    ]

    result = format_week_summary(
        expenses
    )

    assert (
        today.strftime("%a")
        in result
        or str(today.day) in result
    )

    assert (
        yesterday.strftime("%a")
        in result
        or str(yesterday.day)
        in result
    )