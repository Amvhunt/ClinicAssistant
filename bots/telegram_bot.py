"""CarePlus Clinic – Telegram Bot Integration.

This bot connects Telegram to the CarePlus FastAPI backend, giving users
the full booking experience directly inside Telegram.

Setup
─────
1. Create a bot with @BotFather on Telegram:
   - Send /newbot
   - Choose a name (e.g. "CarePlus Clinic")
   - Choose a username (e.g. "careplus_clinic_bot")
   - Copy the token you receive

2. Add the token to your .env:
   TELEGRAM_BOT_TOKEN=123456789:ABCdefGHI...

3. Install dependencies:
   uv sync --extra bots

4. Make sure the FastAPI backend is running:
   uv run python main.py

5. Start the bot:
   uv run python bots/telegram_bot.py
"""

import os
import sys
import logging
from pathlib import Path

import httpx
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
    ContextTypes,
)

# ── Setup ────────────────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

load_dotenv(PROJECT_ROOT / ".env")

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
API_BASE = os.getenv("CAREPLUS_API_URL", "http://localhost:8000")

if not TELEGRAM_BOT_TOKEN:
    print("ERROR: Set TELEGRAM_BOT_TOKEN in your .env file.")
    print("Get one from @BotFather on Telegram.")
    sys.exit(1)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("careplus-telegram")

http_client = httpx.AsyncClient(base_url=API_BASE, timeout=30.0)


# ── Helpers ──────────────────────────────────────────────────────────

def session_id_for(chat_id: int) -> str:
    """Each Telegram chat gets a stable session ID."""
    return f"tg-{chat_id}"


async def send_to_api(chat_id: int, message: str) -> dict:
    """Send a message to the CarePlus API and return the response."""
    sid = session_id_for(chat_id)
    try:
        r = await http_client.post(
            "/api/chat",
            json={"session_id": sid, "message": message},
        )
        r.raise_for_status()
        return r.json()
    except httpx.HTTPError as e:
        logger.error(f"API error for chat {chat_id}: {e}")
        return {
            "assistant_message": "Sorry, I couldn't connect to the booking system. Please try again.",
            "options": [],
            "stage": "error",
        }


def build_keyboard(options: list[str]) -> InlineKeyboardMarkup | None:
    """Convert API options into Telegram inline keyboard buttons."""
    if not options:
        return None

    # Arrange buttons: 2 per row for short labels, 1 per row for long
    rows = []
    row = []
    for opt in options:
        btn = InlineKeyboardButton(text=opt, callback_data=opt[:64])  # callback_data max 64 bytes
        if len(opt) > 20:
            # Long label gets its own row
            if row:
                rows.append(row)
                row = []
            rows.append([btn])
        else:
            row.append(btn)
            if len(row) == 2:
                rows.append(row)
                row = []
    if row:
        rows.append(row)

    return InlineKeyboardMarkup(rows)


def format_message(text: str) -> str:
    """Convert the API's markdown-style formatting to Telegram's MarkdownV2.
    
    Keeps it simple – just handles **bold** and leaves the rest as-is.
    """
    # Telegram MarkdownV2 uses *bold* (single asterisk)
    # Our API uses **bold** (double asterisk)
    result = text.replace("**", "*")
    return result


# ── Handlers ─────────────────────────────────────────────────────────

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start – begin a new booking session."""
    data = await send_to_api(update.effective_chat.id, "Hi")
    keyboard = build_keyboard(data.get("options", []))
    await update.message.reply_text(
        data["assistant_message"],
        reply_markup=keyboard,
    )


async def cmd_restart(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /restart – reset the session and start fresh."""
    sid = session_id_for(update.effective_chat.id)
    try:
        await http_client.delete(f"/api/session/{sid}")
    except httpx.HTTPError:
        pass
    await cmd_start(update, context)


async def cmd_language(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /language – show language picker."""
    try:
        r = await http_client.get("/api/languages")
        languages = r.json()
    except httpx.HTTPError:
        await update.message.reply_text("Couldn't fetch languages. Try again later.")
        return

    buttons = [
        [InlineKeyboardButton(text=f"{name}", callback_data=f"lang:{code}")]
        for code, name in languages.items()
    ]
    await update.message.reply_text(
        "🌐 Choose your preferred language:",
        reply_markup=InlineKeyboardMarkup(buttons),
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle any text message from the user."""
    text = update.message.text
    data = await send_to_api(update.effective_chat.id, text)

    reply = data["assistant_message"]
    keyboard = build_keyboard(data.get("options", []))

    # If booking completed, add calendar link
    if data.get("google_cal_link"):
        keyboard_rows = keyboard.inline_keyboard if keyboard else []
        keyboard_rows.append([
            InlineKeyboardButton("📅 Add to Calendar", url=data["google_cal_link"])
        ])
        keyboard = InlineKeyboardMarkup(keyboard_rows)

    await update.message.reply_text(reply, reply_markup=keyboard)


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle inline keyboard button presses."""
    query = update.callback_query
    await query.answer()

    callback_data = query.data

    # Language selection
    if callback_data.startswith("lang:"):
        lang_code = callback_data.split(":")[1]
        sid = session_id_for(query.message.chat_id)
        try:
            await http_client.post(
                "/api/language",
                json={"session_id": sid, "language": lang_code},
            )
            await query.edit_message_text(f"✅ Language set to: {lang_code.upper()}")
        except httpx.HTTPError:
            await query.edit_message_text("Failed to set language. Try /language again.")
        return

    # Regular option – send as a message to the API
    data = await send_to_api(query.message.chat_id, callback_data)

    reply = data["assistant_message"]
    keyboard = build_keyboard(data.get("options", []))

    if data.get("google_cal_link"):
        keyboard_rows = keyboard.inline_keyboard if keyboard else []
        keyboard_rows.append([
            InlineKeyboardButton("📅 Add to Calendar", url=data["google_cal_link"])
        ])
        keyboard = InlineKeyboardMarkup(keyboard_rows)

    await query.edit_message_text(reply, reply_markup=keyboard)


# ── Main ─────────────────────────────────────────────────────────────

def main():
    print("🤖 Starting CarePlus Telegram Bot...")
    print(f"   API: {API_BASE}")
    print("   Send /start to your bot on Telegram to begin.\n")

    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("restart", cmd_restart))
    app.add_handler(CommandHandler("language", cmd_language))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_handler(CallbackQueryHandler(handle_callback))

    app.run_polling()


if __name__ == "__main__":
    main()
