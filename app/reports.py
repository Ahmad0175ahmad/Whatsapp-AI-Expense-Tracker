from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Dict

from app.database import Expense

CATEGORY_EMOJI = {
    "Groceries": "🛒",
    "Food & Dining": "🍽",
    "Transport": "⛽",
    "Utilities": "💡",
    "Shopping": "🛍",
    "Health": "💊",
    "Entertainment": "🎬",
    "Education": "📚",
    "Rent": "🏠",
    "Other": "📦",
}

SEPARATOR = "━━━━━━━━━━━━━━"

HELP_TEXT = f"""
📘 *WhatsApp Expense Tracker Help*

{SEPARATOR}

🧾 *Add Expenses*
• Spent 1200 on groceries
• Petrol 3000
• Rs 500 lunch

📊 *Reports*
• monthly report
• today
• this week

💰 *Set Budget*
• set budget 20000

↩️ *Undo Last Entry*
• undo
• delete last

❓ *Custom Questions*
• How much did I spend on food?
• Which category costs most?
• How much on transport this week?

🆘 *Help*
• help

{SEPARATOR}

💡 Tip: You can chat naturally in English or Urdu.
""".strip()


def format_expense_confirmation(
    amount: float,
    category: str,
    description: str,
    expense_date: date,
    monthly_total: float,
    budget: float | None,
    currency: str = "Rs",
) -> str:
    """Format expense confirmation message."""

    emoji = CATEGORY_EMOJI.get(category, "📦")

    lines = ["✅ *Saved!*"]

    if description:
        lines.append(f"📝 {description}")

    lines.append(f"{emoji} Category: {category}")
    lines.append(f"💰 Amount: {currency} {amount:,.0f}")

    if expense_date == date.today():
        lines.append("📅 Date: today")
    else:
        lines.append(
            f"📅 Date: {expense_date.strftime('%d %b')}"
        )

    lines.append("")

    lines.append(
        f"This month in {category}: "
        f"{currency} {monthly_total:,.0f}"
    )

    if budget and budget > 0:
        pct = (monthly_total / budget) * 100

        if pct >= 100:
            lines.append(
                "🚨 Monthly budget exceeded!"
            )

        elif pct >= 80:
            lines.append(
                f"⚠️ {pct:.0f}% of monthly budget used"
            )

    return "\n".join(lines)


def format_monthly_report(
    expenses: list[Expense],
    year: int,
    month: int,
    budget: float | None,
    currency: str = "Rs",
    prev_total: float | None = None,
) -> str:
    """Format monthly report."""

    month_name = date(
        year,
        month,
        1,
    ).strftime("%B %Y")

    if not expenses:
        return (
            f"📭 No expenses recorded for "
            f"{month_name}."
        )

    total = sum(e.amount for e in expenses)

    category_totals: Dict[str, float] = defaultdict(
        float
    )

    for expense in expenses:
        category_totals[
            expense.category
        ] += expense.amount

    sorted_categories = sorted(
        category_totals.items(),
        key=lambda x: x[1],
        reverse=True,
    )

    lines = [
        f"📊 *{month_name} Report*",
        SEPARATOR,
    ]

    for category, amount in sorted_categories:
        pct = (
            (amount / total) * 100
            if total > 0
            else 0
        )

        emoji = CATEGORY_EMOJI.get(
            category,
            "📦",
        )

        lines.append(
            f"{emoji} {category} — "
            f"{currency} {amount:,.0f} "
            f"({pct:.0f}%)"
        )

    lines.append(SEPARATOR)

    lines.append(
        f"💸 Total: {currency} {total:,.0f}"
    )

    if prev_total and prev_total > 0:
        delta = (
            (total - prev_total)
            / prev_total
        ) * 100

        trend = "📈" if delta >= 0 else "📉"

        lines.append(
            f"{trend} vs last month: "
            f"{delta:+.0f}%"
        )

    if budget and budget > 0:
        pct_used = (total / budget) * 100

        if pct_used >= 100:
            lines.append(
                "🚨 Monthly budget exceeded!"
            )

        elif pct_used >= 80:
            lines.append(
                f"⚠️ {pct_used:.0f}% "
                f"of monthly budget used"
            )

    lines.append(
        f"🔢 {len(expenses)} transactions"
    )

    return "\n".join(lines)


def format_today_summary(
    expenses: list[Expense],
    currency: str = "Rs",
) -> str:
    """Format today's summary."""

    if not expenses:
        return (
            "📭 No expenses today. "
            "Great saving!"
        )

    total = sum(e.amount for e in expenses)

    lines = [
        "📅 *Today's Expenses*",
        SEPARATOR,
    ]

    for expense in expenses:
        emoji = CATEGORY_EMOJI.get(
            expense.category,
            "📦",
        )

        label = (
            expense.description
            or expense.category
        )

        lines.append(
            f"{emoji} {label} — "
            f"{currency} {expense.amount:,.0f}"
        )

    lines.append(SEPARATOR)

    lines.append(
        f"💸 Total: {currency} {total:,.0f}"
    )

    return "\n".join(lines)


def format_week_summary(
    expenses: list[Expense],
    currency: str = "Rs",
) -> str:
    """Format weekly summary."""

    if not expenses:
        return "📭 No expenses this week."

    grouped: Dict[date, float] = defaultdict(
        float
    )

    for expense in expenses:
        grouped[
            expense.expense_date
        ] += expense.amount

    sorted_days = sorted(grouped.items())

    grand_total = sum(grouped.values())

    lines = [
        "📅 *This Week*",
        SEPARATOR,
    ]

    for day, total in sorted_days:
        lines.append(
            f"{day.strftime('%a %d')}: "
            f"{currency} {total:,.0f}"
        )

    lines.append(SEPARATOR)

    lines.append(
        f"💸 Total: {currency} "
        f"{grand_total:,.0f}"
    )

    return "\n".join(lines)