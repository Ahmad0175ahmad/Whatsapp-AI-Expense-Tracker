from __future__ import annotations

import logging
from datetime import date, datetime

from app.ai_processor import (
    INTENT_BUDGET,
    INTENT_EXPENSE,
    INTENT_HELP,
    INTENT_QUERY,
    INTENT_REPORT,
    INTENT_TODAY,
    INTENT_UNDO,
    INTENT_UNKNOWN,
    INTENT_WEEK,
    answer_custom_query,
    parse_message,
)
from app.database import (
    delete_last_expense,
    get_db,
    get_monthly_expenses,
    get_or_create_user,
    get_today_expenses,
    get_week_expenses,
    save_expense,
    set_user_budget,
)
from app.reports import (
    HELP_TEXT,
    format_expense_confirmation,
    format_monthly_report,
    format_today_summary,
    format_week_summary,
)
from app.whatsapp import send_whatsapp

logger = logging.getLogger(__name__)


async def handle_message(
    phone: str,
    message: str,
) -> None:
    """Handle a single incoming WhatsApp message."""

    db = None

    try:
        parsed = parse_message(message)

        intent = parsed.get(
            "intent",
            INTENT_UNKNOWN,
        )

        db = get_db()

        user = get_or_create_user(
            db,
            phone,
        )

        # ─────────────────────────────────────
        # ADD EXPENSE
        # ─────────────────────────────────────

        if intent == INTENT_EXPENSE:
            amount = float(
                parsed.get("amount", 0)
            )

            if amount <= 0:
                send_whatsapp(
                    phone,
                    (
                        "⚠️ I couldn't detect "
                        "an amount.\n"
                        "Try: *Spent 500 "
                        "on groceries*"
                    ),
                )

                return

            category = parsed.get(
                "category",
                "Other",
            )

            description = parsed.get(
                "description",
                "",
            )

            date_str = parsed.get(
                "date",
                date.today().isoformat(),
            )

            try:
                expense_date = (
                    date.fromisoformat(
                        date_str
                    )
                )

            except ValueError:
                expense_date = date.today()

            save_expense(
                db,
                user,
                amount,
                category,
                description,
                expense_date,
            )

            now = datetime.now()

            monthly_expenses = (
                get_monthly_expenses(
                    db,
                    user,
                    now.year,
                    now.month,
                )
            )

            category_total = sum(
                e.amount
                for e in monthly_expenses
                if e.category == category
            )

            reply = (
                format_expense_confirmation(
                    amount,
                    category,
                    description,
                    expense_date,
                    category_total,
                    user.budget,
                    user.currency,
                )
            )

            send_whatsapp(
                phone,
                reply,
            )

        # ─────────────────────────────────────
        # MONTHLY REPORT
        # ─────────────────────────────────────

        elif intent == INTENT_REPORT:
            now = datetime.now()

            expenses = (
                get_monthly_expenses(
                    db,
                    user,
                    now.year,
                    now.month,
                )
            )

            if now.month == 1:
                prev_month = 12
                prev_year = now.year - 1

            else:
                prev_month = now.month - 1
                prev_year = now.year

            prev_expenses = (
                get_monthly_expenses(
                    db,
                    user,
                    prev_year,
                    prev_month,
                )
            )

            prev_total = sum(
                e.amount
                for e in prev_expenses
            )

            prev_total = (
                prev_total
                if prev_total > 0
                else None
            )

            reply = format_monthly_report(
                expenses,
                now.year,
                now.month,
                user.budget,
                user.currency,
                prev_total,
            )

            send_whatsapp(
                phone,
                reply,
            )

        # ─────────────────────────────────────
        # TODAY SUMMARY
        # ─────────────────────────────────────

        elif intent == INTENT_TODAY:
            expenses = get_today_expenses(
                db,
                user,
            )

            reply = format_today_summary(
                expenses,
                user.currency,
            )

            send_whatsapp(
                phone,
                reply,
            )

        # ─────────────────────────────────────
        # WEEK SUMMARY
        # ─────────────────────────────────────

        elif intent == INTENT_WEEK:
            expenses = get_week_expenses(
                db,
                user,
            )

            reply = format_week_summary(
                expenses,
                user.currency,
            )

            send_whatsapp(
                phone,
                reply,
            )

        # ─────────────────────────────────────
        # CUSTOM QUERY
        # ─────────────────────────────────────

        elif intent == INTENT_QUERY:
            now = datetime.now()

            expenses = (
                get_monthly_expenses(
                    db,
                    user,
                    now.year,
                    now.month,
                )
            )

            if not expenses:
                send_whatsapp(
                    phone,
                    (
                        "📭 No expenses "
                        "this month "
                        "to answer that."
                    ),
                )

                return

            expenses_text = "\n".join(
                [
                    (
                        f"{e.expense_date} | "
                        f"{e.category} | "
                        f"{user.currency} "
                        f"{e.amount:,.0f} | "
                        f"{e.description}"
                    )
                    for e in expenses
                ]
            )

            query = parsed.get(
                "query",
                message,
            )

            reply = answer_custom_query(
                query,
                expenses_text,
            )

            send_whatsapp(
                phone,
                reply,
            )

        # ─────────────────────────────────────
        # UNDO
        # ─────────────────────────────────────

        elif intent == INTENT_UNDO:
            deleted = (
                delete_last_expense(
                    db,
                    user,
                )
            )

            if deleted:
                send_whatsapp(
                    phone,
                    "↩️ Last expense deleted!",
                )

            else:
                send_whatsapp(
                    phone,
                    (
                        "❌ No expenses "
                        "found to delete."
                    ),
                )

        # ─────────────────────────────────────
        # SET BUDGET
        # ─────────────────────────────────────

        elif intent == INTENT_BUDGET:
            amount = float(
                parsed.get("amount", 0)
            )

            if amount <= 0:
                send_whatsapp(
                    phone,
                    (
                        "⚠️ Invalid budget.\n"
                        "Try: *set budget "
                        "20000*"
                    ),
                )

                return

            set_user_budget(
                db,
                user,
                amount,
            )

            now = datetime.now()

            expenses = (
                get_monthly_expenses(
                    db,
                    user,
                    now.year,
                    now.month,
                )
            )

            total_so_far = sum(
                e.amount
                for e in expenses
            )

            pct = (
                (total_so_far / amount)
                * 100
            )

            reply = (
                f"💰 Budget set to "
                f"{user.currency} "
                f"{amount:,.0f}\n"
                f"📊 Used: {pct:.0f}%"
            )

            if pct >= 100:
                reply += (
                    "\n🚨 Budget exceeded!"
                )

            elif pct >= 80:
                reply += (
                    "\n⚠️ Near budget limit"
                )

            send_whatsapp(
                phone,
                reply,
            )

        # ─────────────────────────────────────
        # HELP
        # ─────────────────────────────────────

        elif intent == INTENT_HELP:
            send_whatsapp(
                phone,
                HELP_TEXT,
            )

        # ─────────────────────────────────────
        # UNKNOWN
        # ─────────────────────────────────────

        else:
            send_whatsapp(
                phone,
                (
                    "🤔 I didn't understand "
                    "that.\n"
                    "Try: *Spent 500 on "
                    "groceries* or type "
                    "*help*"
                ),
            )

    except Exception:
        logger.exception(
            "Error handling message"
        )

        send_whatsapp(
            phone,
            (
                "⚠️ Something went wrong. "
                "Try again."
            ),
        )

    finally:
        if db:
            db.close()