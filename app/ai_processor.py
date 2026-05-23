from __future__ import annotations

import json
import logging
import os
from datetime import date

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

logger = logging.getLogger(__name__)

client = Groq(
    api_key=os.environ.get("GROQ_API_KEY", "")
)

MODEL_NAME = "llama-3.3-70b-versatile"

INTENT_EXPENSE = "add_expense"
INTENT_REPORT = "monthly_report"
INTENT_TODAY = "today_summary"
INTENT_WEEK = "week_summary"
INTENT_QUERY = "custom_query"
INTENT_UNDO = "undo"
INTENT_BUDGET = "set_budget"
INTENT_HELP = "help"
INTENT_UNKNOWN = "unknown"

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

SYSTEM_PROMPT = """
You are an AI that parses WhatsApp expense messages. Return ONLY valid JSON. No markdown fences, no explanation, no extra text.

Today is {TODAY}.

Possible intents and their JSON shapes:

1. add_expense — user is logging a purchase
{"intent":"add_expense","amount":<float>,"category":"<category>","description":"<1-4 words>","date":"<YYYY-MM-DD>","confidence":<0.0-1.0>}

2. set_budget — user sets a monthly spending limit
{"intent":"set_budget","amount":<float>}

3. monthly_report — user wants their monthly summary (keywords: report, monthly, this month, mahina)
{"intent":"monthly_report"}

4. today_summary — user wants today's spending (keywords: today, aaj, daily)
{"intent":"today_summary"}

5. week_summary — user wants this week's spending (keywords: week, hafta)
{"intent":"week_summary"}

6. custom_query — user asks a specific question about their spending
{"intent":"custom_query","query":"<cleaned question>"}

7. undo — user wants to delete the last entry (keywords: undo, delete last, galat, cancel)
{"intent":"undo"}

8. help — user asks what commands are available
{"intent":"help"}

9. unknown — none of the above
{"intent":"unknown"}

CATEGORY RULES (pick exactly one from the list):
- Groceries: grocery, groceries, sabzi, atta, flour, doodh, milk, vegetables, fruits
- Food & Dining: lunch, dinner, breakfast, chai, tea, food, pizza, burger, restaurant, cafe, khana
- Transport: petrol, fuel, uber, careem, bus, rickshaw, taxi, metro, car
- Utilities: electricity, bijli, gas, internet, wifi, water bill, bill
- Shopping: clothes, shoes, kapray, amazon, daraz, mall, market
- Health: doctor, medicine, dawa, clinic, hospital, pharmacy, lab test
- Entertainment: movie, cinema, netflix, spotify, game, ticket
- Education: fee, school, university, book, course, tuition
- Rent: rent, kiraya, house, apartment, flat
- Other: anything that doesn't clearly fit above

AMOUNT RULES:
- "1200", "1,200", "Rs 1200" → 1200.0
- "1.2k", "1.2K" → 1200.0
- "500 rupees" → 500.0
- If no amount found → 0.0

DATE RULES:
- "yesterday", "kal" → today minus 1 day
- "last Monday" → compute the last Monday date
- No date mentioned → today ({TODAY})
- Always output as YYYY-MM-DD

CONFIDENCE: 1.0 if amount and category are very clear, lower if ambiguous.
"""


def parse_message(message: str) -> dict:
    """Parse a user expense message into structured JSON."""

    try:
        prompt = SYSTEM_PROMPT.replace(
            "{TODAY}",
            date.today().isoformat(),
        )

        completion = client.chat.completions.create(
            model=MODEL_NAME,
            temperature=0.1,
            max_tokens=400,
            messages=[
                {
                    "role": "system",
                    "content": prompt,
                },
                {
                    "role": "user",
                    "content": message,
                },
            ],
        )

        response_text = (
            completion.choices[0]
            .message.content.strip()
        )

        parsed = json.loads(response_text)

        logger.info(
            "Parsed message successfully: %s",
            parsed.get("intent"),
        )

        return parsed

    except json.JSONDecodeError as exc:
        logger.exception(
            "Invalid JSON from Groq: %s",
            exc,
        )

        return {"intent": INTENT_UNKNOWN}

    except Exception as exc:
        logger.exception(
            "Error parsing message: %s",
            exc,
        )

        return {"intent": INTENT_UNKNOWN}


def answer_custom_query(
    query: str,
    expenses_text: str,
) -> str:
    """Answer a user's custom expense question."""

    try:
        completion = client.chat.completions.create(
            model=MODEL_NAME,
            temperature=0.1,
            max_tokens=400,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a personal finance assistant. "
                        "Answer the user's question based on their "
                        "expense data. Be concise, use Rs for currency, "
                        "no markdown headers, plain WhatsApp-friendly "
                        "text with emojis only."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"My expenses this month:\n"
                        f"{expenses_text}\n\n"
                        f"Question: {query}"
                    ),
                },
            ],
        )

        response = (
            completion.choices[0]
            .message.content.strip()
        )

        return response

    except Exception as exc:
        logger.exception(
            "Error answering custom query: %s",
            exc,
        )

        return "Sorry, couldn't process that right now."