from __future__ import annotations

import logging
from datetime import datetime

from app.database import (
    get_all_users,
    get_db,
    get_today_expenses,
)
from app.reports import format_today_summary
from app.whatsapp import send_whatsapp

logger = logging.getLogger(__name__)


async def send_daily_summaries() -> None:
    """Send daily expense summaries to users."""

    db = None
    sent_count = 0

    try:
        db = get_db()

        users = get_all_users(db)

        for user in users:
            try:
                expenses = get_today_expenses(
                    db,
                    user,
                )

                if not expenses:
                    continue

                header = (
                    f"🌙 *Daily Summary — "
                    f"{datetime.now().strftime('%d %b %Y')}*"
                    f"\n\n"
                )

                body = format_today_summary(
                    expenses,
                    currency=user.currency,
                )

                send_whatsapp(
                    user.phone,
                    header + body,
                )

                sent_count += 1

            except Exception:
                logger.exception(
                    "Failed sending summary to %s",
                    user.phone,
                )

                continue

        logger.info(
            "Daily summaries sent: %s",
            sent_count,
        )

    except Exception:
        logger.exception(
            "Scheduler failed"
        )

    finally:
        if db:
            db.close()