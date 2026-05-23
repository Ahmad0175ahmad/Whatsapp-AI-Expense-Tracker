from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from apscheduler.schedulers.asyncio import (
    AsyncIOScheduler,
)
from dotenv import load_dotenv
from fastapi import (
    BackgroundTasks,
    FastAPI,
    HTTPException,
    Query,
    Request,
)
from fastapi.responses import (
    PlainTextResponse,
)

from app.database import init_db
from app.handler import handle_message
from app.scheduler import (
    send_daily_summaries,
)

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
)

logger = logging.getLogger(__name__)

META_VERIFY_TOKEN = os.environ.get(
    "META_VERIFY_TOKEN",
    "",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""

    init_db()

    scheduler = AsyncIOScheduler()

    scheduler.add_job(
        send_daily_summaries,
        "cron",
        hour=16,
        minute=0,
    )

    scheduler.start()

    logger.info(
        "Scheduler started"
    )

    yield

    scheduler.shutdown()

    logger.info(
        "Scheduler shutdown"
    )


app = FastAPI(
    title="WhatsApp Expense Tracker",
    lifespan=lifespan,
)


async def safe_handle_message(
    phone: str,
    text: str,
) -> None:
    """Run handler safely."""

    try:
        print(
            f"\n🚀 HANDLE MESSAGE STARTED"
        )

        print(f"📱 Phone: {phone}")

        print(f"💬 Text: {text}")

        await handle_message(
            phone,
            text,
        )

        print(
            "✅ HANDLE MESSAGE FINISHED"
        )

    except Exception as e:
        print(
            "\n🚨 HANDLE MESSAGE ERROR"
        )

        print(str(e))

        logger.exception(
            "Background task failed"
        )


@app.get("/webhook")
async def verify_webhook(
    hub_mode: str = Query(
        ...,
        alias="hub.mode",
    ),
    hub_verify_token: str = Query(
        ...,
        alias="hub.verify_token",
    ),
    hub_challenge: str = Query(
        ...,
        alias="hub.challenge",
    ),
):
    """Verify Meta webhook."""

    print(
        "\n🔐 WEBHOOK VERIFICATION REQUEST"
    )

    print(
        f"hub_mode={hub_mode}"
    )

    print(
        f"hub_verify_token={hub_verify_token}"
    )

    if (
        hub_mode == "subscribe"
        and hub_verify_token
        == META_VERIFY_TOKEN
    ):
        print(
            "✅ WEBHOOK VERIFIED"
        )

        return PlainTextResponse(
            hub_challenge,
            status_code=200,
        )

    print(
        "❌ WEBHOOK VERIFICATION FAILED"
    )

    raise HTTPException(
        status_code=403,
        detail="Verification failed",
    )


@app.post("/webhook")
async def receive_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
):
    """Receive incoming WhatsApp messages."""

    try:
        print(
            "\n🔥 WEBHOOK HIT"
        )

        data = await request.json()

        print(
            "\n📦 FULL PAYLOAD:"
        )

        print(data)

        if "entry" not in data:
            print(
                "❌ No entry field"
            )

            return {"status": "ok"}

        entry = data["entry"][0]

        print(
            "\n✅ ENTRY FOUND"
        )

        changes = entry["changes"][0]

        print(
            "\n✅ CHANGES FOUND"
        )

        value = changes["value"]

        print(
            "\n📨 VALUE:"
        )

        print(value)

        if "messages" not in value:
            print(
                "❌ No messages field"
            )

            return {"status": "ok"}

        messages = value["messages"]

        if not messages:
            print(
                "❌ Empty messages list"
            )

            return {"status": "ok"}

        message = messages[0]

        print(
            "\n📩 MESSAGE:"
        )

        print(message)

        message_type = message.get(
            "type"
        )

        print(
            f"\n🧾 MESSAGE TYPE: {message_type}"
        )

        if message_type != "text":
            print(
                "❌ Not a text message"
            )

            return {"status": "ok"}

        phone = message.get(
            "from"
        )

        print(
            f"\n📱 FROM: {phone}"
        )

        text_data = message.get(
            "text",
            {},
        )

        text = (
            text_data.get(
                "body",
                "",
            ).strip()
        )

        print(
            f"\n💬 TEXT: {text}"
        )

        if not phone:
            print(
                "❌ Missing phone number"
            )

            return {"status": "ok"}

        if not text:
            print(
                "❌ Empty text"
            )

            return {"status": "ok"}

        print(
            "\n🚀 ADDING BACKGROUND TASK"
        )

        background_tasks.add_task(
            safe_handle_message,
            phone,
            text,
        )

        print(
            "✅ BACKGROUND TASK ADDED"
        )

    except Exception as e:
        print(
            "\n🚨 WEBHOOK ERROR"
        )

        print(str(e))

        logger.exception(
            "Webhook processing failed"
        )

    return {"status": "ok"}


@app.get("/health")
async def health_check():
    """Health check endpoint."""

    print(
        "\n💚 HEALTH CHECK"
    )

    return {
        "status": "ok",
        "service": (
            "whatsapp-expense-tracker"
        ),
    }