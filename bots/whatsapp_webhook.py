"""CarePlus Clinic – WhatsApp Integration.

This module adds WhatsApp webhook endpoints to the FastAPI app.
It supports two providers – choose one based on your setup:

  A) Twilio WhatsApp Sandbox (easiest for development)
  B) Meta Cloud API / WhatsApp Business Platform (production)


Setup – Option A: Twilio WhatsApp Sandbox
─────────────────────────────────────────
1. Sign up at https://www.twilio.com and go to:
   Console → Messaging → Try it out → Send a WhatsApp message

2. Follow the sandbox instructions – you'll send a join code from
   your phone to Twilio's sandbox number.

3. In the Twilio console, set the webhook URL:
   "When a message comes in" → https://YOUR_DOMAIN/api/webhooks/whatsapp/twilio
   Method: POST

4. Add to your .env:
   TWILIO_ACCOUNT_SID=ACxxxxxxxx
   TWILIO_AUTH_TOKEN=xxxxxxxx
   TWILIO_WHATSAPP_NUMBER=whatsapp:+14155238886  (sandbox number)
   WHATSAPP_PROVIDER=twilio

5. For production: apply for a Twilio WhatsApp Business number.


Setup – Option B: Meta Cloud API
─────────────────────────────────
1. Go to https://developers.facebook.com → Create App → Business type

2. Add the WhatsApp product to your app.

3. In WhatsApp → Configuration, set the webhook:
   Callback URL: https://YOUR_DOMAIN/api/webhooks/whatsapp/meta
   Verify token: (set WHATSAPP_VERIFY_TOKEN in .env)
   Subscribe to: messages

4. Add to your .env:
   WHATSAPP_PROVIDER=meta
   META_WHATSAPP_TOKEN=EAAxxxxxxx   (permanent system user token)
   META_PHONE_NUMBER_ID=123456789   (your WhatsApp Business phone number ID)
   WHATSAPP_VERIFY_TOKEN=my-secret-verify-token


Running
───────
The webhook routes are registered automatically when you include this
router in your FastAPI app. See the bottom of this file for how to
mount it, or add to api/main.py:

    from bots.whatsapp_webhook import whatsapp_router
    app.include_router(whatsapp_router)
"""

import os
import hmac
import hashlib
import logging
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import APIRouter, Request, HTTPException

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

logger = logging.getLogger("careplus-whatsapp")

# ── Config ───────────────────────────────────────────────────────────

WHATSAPP_PROVIDER = os.getenv("WHATSAPP_PROVIDER", "twilio")  # "twilio" or "meta"
API_BASE = os.getenv("CAREPLUS_API_URL", "http://localhost:8000")

# Twilio config
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
TWILIO_WHATSAPP_NUMBER = os.getenv("TWILIO_WHATSAPP_NUMBER", "")

# Meta config
META_WHATSAPP_TOKEN = os.getenv("META_WHATSAPP_TOKEN", "")
META_PHONE_NUMBER_ID = os.getenv("META_PHONE_NUMBER_ID", "")
WHATSAPP_VERIFY_TOKEN = os.getenv("WHATSAPP_VERIFY_TOKEN", "careplus-verify")


whatsapp_router = APIRouter(prefix="/api/webhooks/whatsapp", tags=["whatsapp"])

http_client = httpx.AsyncClient(base_url=API_BASE, timeout=30.0)


# ── Shared helper ────────────────────────────────────────────────────

async def process_incoming(phone: str, message: str) -> str:
    """Send the user's message to CarePlus API, return assistant response."""
    session_id = f"wa-{phone}"
    try:
        r = await http_client.post(
            "/api/chat",
            json={"session_id": session_id, "message": message},
        )
        r.raise_for_status()
        data = r.json()

        reply = data["assistant_message"]

        # Append options as numbered list so user can reply with a number
        options = data.get("options", [])
        if options:
            reply += "\n\n"
            for i, opt in enumerate(options, 1):
                reply += f"{i}. {opt}\n"
            reply += "\n_Reply with a number or type your answer._"

        # Append calendar link if booking completed
        if data.get("google_cal_link"):
            reply += f"\n\n📅 Add to calendar:\n{data['google_cal_link']}"

        return reply

    except httpx.HTTPError as e:
        logger.error(f"API error for {phone}: {e}")
        return "Sorry, something went wrong. Please try again."


# ══════════════════════════════════════════════════════════════════════
#  OPTION A: TWILIO WHATSAPP
# ══════════════════════════════════════════════════════════════════════

@whatsapp_router.post("/twilio")
async def twilio_webhook(request: Request):
    """Receive incoming WhatsApp messages from Twilio."""
    form = await request.form()

    from_number = form.get("From", "")       # e.g. "whatsapp:+2348012345678"
    body = form.get("Body", "").strip()
    phone = from_number.replace("whatsapp:", "")

    if not body:
        return {"status": "ignored"}

    logger.info(f"[Twilio WA] {phone}: {body}")

    # Get response from CarePlus
    reply_text = await process_incoming(phone, body)

    # Send reply via Twilio API
    try:
        async with httpx.AsyncClient() as client:
            await client.post(
                f"https://api.twilio.com/2010-04-01/Accounts/{TWILIO_ACCOUNT_SID}/Messages.json",
                auth=(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN),
                data={
                    "From": TWILIO_WHATSAPP_NUMBER,
                    "To": from_number,
                    "Body": reply_text,
                },
            )
    except httpx.HTTPError as e:
        logger.error(f"Twilio send error: {e}")

    # Return TwiML empty response (Twilio expects XML but accepts empty 200)
    return {"status": "ok"}


# ══════════════════════════════════════════════════════════════════════
#  OPTION B: META CLOUD API
# ══════════════════════════════════════════════════════════════════════

@whatsapp_router.get("/meta")
async def meta_verify(request: Request):
    """Meta webhook verification (GET request during setup)."""
    params = dict(request.query_params)

    # Meta sends params as hub.mode / hub.challenge / hub.verify_token
    # but some proxies convert dots to underscores, so check both
    mode = params.get("hub.mode") or params.get("hub_mode", "")
    challenge = params.get("hub.challenge") or params.get("hub_challenge", "")
    token = params.get("hub.verify_token") or params.get("hub_verify_token", "")

    logger.info(f"Meta verify: mode={mode}, token={token}, challenge={challenge}")

    if mode == "subscribe" and token == WHATSAPP_VERIFY_TOKEN:
        logger.info("Meta webhook verified successfully")
        return int(challenge)

    logger.warning(f"Verification failed. Expected token: {WHATSAPP_VERIFY_TOKEN}, got: {token}")
    raise HTTPException(403, "Verification failed")


@whatsapp_router.post("/meta")
async def meta_webhook(request: Request):
    """Receive incoming WhatsApp messages from Meta Cloud API."""
    payload = await request.json()

    # Meta sends various event types – we only care about messages
    try:
        entry = payload.get("entry", [{}])[0]
        changes = entry.get("changes", [{}])[0]
        value = changes.get("value", {})
        messages = value.get("messages", [])
    except (IndexError, KeyError):
        return {"status": "ignored"}

    for msg in messages:
        if msg.get("type") != "text":
            continue

        phone = msg.get("from", "")
        body = msg.get("text", {}).get("body", "").strip()

        if not body:
            continue

        logger.info(f"[Meta WA] {phone}: {body}")

        reply_text = await process_incoming(phone, body)

        # Send reply via Meta Cloud API
        try:
            async with httpx.AsyncClient() as client:
                await client.post(
                    f"https://graph.facebook.com/v21.0/{META_PHONE_NUMBER_ID}/messages",
                    headers={
                        "Authorization": f"Bearer {META_WHATSAPP_TOKEN}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "messaging_product": "whatsapp",
                        "to": phone,
                        "type": "text",
                        "text": {"body": reply_text},
                    },
                )
        except httpx.HTTPError as e:
            logger.error(f"Meta send error: {e}")

    return {"status": "ok"}


# ── Registration helper ──────────────────────────────────────────────
# Add this to api/main.py:
#
#   from bots.whatsapp_webhook import whatsapp_router
#   app.include_router(whatsapp_router)
