# 🏥 Clinic Assistant for CarePlus Clinic – AI-Powered Booking System

An intelligent clinic appointment booking chatbot built with **LangGraph + Anthropic Claude + FastAPI + React**, featuring multilingual support, calendar integration, PWA mobile experience, and WhatsApp / Telegram messaging channels.

---

## Architecture

```
┌────────────────────┐  ┌────────────────┐  ┌──────────────────┐
│  React PWA (Vite)  │  │  Telegram Bot  │  │  WhatsApp Webhook│
│  Mobile-installable│  │  Inline buttons│  │  Twilio or Meta  │
└────────┬───────────┘  └───────┬────────┘  └────────┬─────────┘
         │ /api/*               │ /api/chat           │ /api/webhooks/*
         └──────────────────────┼─────────────────────┘
                                │
              ┌─────────────────▼─────────────────────┐
              │           FastAPI Backend              │
              │  Sessions · Chat · Bookings · Webhooks │
              └─────────────────┬─────────────────────┘
                                │
              ┌─────────────────▼─────────────────────┐
              │       LangGraph Agent (Claude)         │
              │  Guardrails · Routing · State Machine  │
              └────┬────────────┬──────────┬──────────┘
                   │            │          │
             ┌─────▼───┐ ┌─────▼────┐ ┌───▼──────────┐
             │Services  │ │Calendar  │ │Notifications │
             │Doctor    │ │.ics gen  │ │Email/SMS/WA  │
             │Booking   │ │Google Cal│ │(stub → prod) │
             └─────┬────┘ └──────────┘ └──────────────┘
                   │
             ┌─────▼──────────────────────────────────┐
             │            SQLite Database              │
             │  doctors · customers · bookings · notif │
             └────────────────────────────────────────┘
```

---

## Project Structure

```
ClinicAssistant/
├── main.py                        # Entry point (uvicorn)
├── pyproject.toml                 # uv dependencies & config
├── pytest.ini
├── .env.example
│
├── data/
│   ├── __init__.py
│   └── db.py                      # SQLite schema, seed data, queries
│
├── services/
│   ├── doctor_service.py          # Speciality / doctor / slot logic
│   ├── booking_service.py         # Customer & booking CRUD
│   └── calendar_service.py        # .ics + Google Calendar links
│
├── agents/
│   ├── booking_agent.py           # LangGraph state machine (Anthropic)
│   └── save_langgraph_flow.py     # Export graph as PNG / Mermaid
│
├── api/
│   └── main.py                    # FastAPI routes + static PWA serving
│
├── bots/
│   ├── telegram_bot.py            # Telegram bot (polling)
│   └── whatsapp_webhook.py        # WhatsApp webhook (Twilio / Meta)
│
├── i18n/
│   └── translations.py            # 7-language support
│
├── notifications/
│   └── service.py                 # Email / SMS / WhatsApp stubs
│
├── frontend/                      # React + Vite + PWA
│   ├── package.json
│   ├── vite.config.js
│   ├── index.html                 # PWA meta tags + SW registration
│   ├── generate_icons.py          # PNG icon generator
│   ├── public/
│   │   ├── manifest.json          # PWA manifest
│   │   ├── sw.js                  # Service worker (offline + push)
│   │   └── icons/
│   │       └── favicon.svg
│   └── src/
│       ├── main.jsx
│       └── App.jsx                # Chat UI component
│
└── tests/
    ├── test_services.py           # pytest: services, calendar, i18n
    └── test_agent.py              # pytest: agent state + LLM tests
```

---

## Quick Start

### Prerequisites

- Python 3.11+ and [uv](https://docs.astral.sh/uv/)
- Node.js 18+
- [Anthropic API key](https://console.anthropic.com/)

### 1. Backend

```bash
cd careplus

# Install
uv sync
uv sync --extra dev     # adds pytest, ruff

# Configure
cp .env.example .env
# Edit .env → add ANTHROPIC_API_KEY

# Run
uv run python main.py
# → http://localhost:8000
# → http://localhost:8000/docs (Swagger)
```

### 2. Frontend (development)

```bash
cd ClinicAssistant/frontend

npm install
npm run dev
# → http://localhost:3000 (proxies /api → :8000)
```

### 3. Frontend (production PWA build)

```bash
cd careplus/frontend

# Generate PWA icons (one-time)
pip install cairosvg
python generate_icons.py

# Build
npm run build
# → dist/ folder is auto-served by FastAPI at http://localhost:8000
```

### 4. Tests

```bash
# Service tests (no API key needed)
uv run pytest

# Include LLM integration tests
uv run pytest -m llm

# Skip LLM tests in CI
uv run pytest -m "not llm"
```

---

## PWA – Progressive Web App

The React frontend is configured as a PWA, which means users can "install" it on their phone's home screen and use it like a native app.

**What's included:**

- `manifest.json` – app name, theme color, icons, standalone display mode
- `sw.js` – service worker for offline caching (cache-first for assets, network-first for API) and push notification support
- Meta tags for iOS Safari (apple-mobile-web-app-capable)
- SVG favicon + PNG icon generator script

**How users install it:**

1. Open the app in Chrome (Android) or Safari (iOS)
2. Android: tap the "Install" banner or Menu → "Add to Home Screen"
3. iOS: tap Share → "Add to Home Screen"
4. The app launches in standalone mode – no browser chrome

**Push notifications** are wired in the service worker. To send them, you'll need a push notification service like [web-push](https://github.com/web-push-libs/web-push) on the backend. The SW already handles displaying them and opening the app on click.

---

## Telegram Bot Setup

### Step 1: Create the Bot

1. Open Telegram and message  
2. Send `/newbot`
3. Choose a display name: `CarePlus Clinic`
4. Choose a username: `careplus_clinic_bot` (must end in `bot`)
5. BotFather will give you a token like `123456789:ABCdef...`

### Step 2: Configure

Add to your `.env`:
```
TELEGRAM_BOT_TOKEN=123456789:ABCdefGHIjklMNOpqrsTUVwxyz
```

### Step 3: Install & Run

```bash
# Install Telegram dependency
uv sync --extra bots

# Make sure FastAPI is running in another terminal
uv run python main.py

# Start the bot
uv run python bots/telegram_bot.py
```

### Step 4: Test

Open Telegram, find your bot by its username, and send `/start`. You'll see the full booking flow with inline keyboard buttons.

**Available commands:**
- `/start` – begin a new booking
- `/restart` – reset session and start over
- `/language` – choose your preferred language

---

## WhatsApp Integration Setup

The WhatsApp integration works as a webhook – WhatsApp sends messages to your server, and your server replies. Choose one of two providers:

### Option A: Twilio WhatsApp Sandbox (easiest)

This is free for development. No Meta business verification needed.

**Step 1:** Sign up at [twilio.com](https://www.twilio.com)

**Step 2:** Go to Console → Messaging → Try it out → Send a WhatsApp message

**Step 3:** Follow the sandbox instructions:
- Send the join code (e.g. `join abc-xyz`) from your phone to the Twilio sandbox number

**Step 4:** Set the webhook URL in Twilio console:
- "When a message comes in" → `https://YOUR_DOMAIN/api/webhooks/whatsapp/twilio`
- Method: `POST`

**Step 5:** Add to `.env`:
```
WHATSAPP_PROVIDER=twilio
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_WHATSAPP_NUMBER=whatsapp:+14155238886
```

**Step 6:** For local development, use [ngrok](https://ngrok.com) to expose your local server:
```bash
ngrok http 8000
# Copy the https URL → set as webhook in Twilio
```

### Option B: Meta Cloud API (production)

For a real WhatsApp Business number with your clinic's identity.

**Step 1:** Go to [developers.facebook.com](https://developers.facebook.com) → Create App → Business type

**Step 2:** Add the WhatsApp product to your app

**Step 3:** In WhatsApp → Configuration, set the webhook:
- Callback URL: `https://YOUR_DOMAIN/api/webhooks/whatsapp/meta`
- Verify token: same as `WHATSAPP_VERIFY_TOKEN` in your `.env`
- Subscribe to: `messages`

**Step 4:** Get a permanent System User token (Settings → Business Settings → System Users)

**Step 5:** Add to `.env`:
```
WHATSAPP_PROVIDER=meta
META_WHATSAPP_TOKEN=EAAxxxxxxxxxxxxxxx
META_PHONE_NUMBER_ID=123456789012345
WHATSAPP_VERIFY_TOKEN=my-secret-verify-token
```

### How It Works

Both providers follow the same flow:

1. Patient sends a WhatsApp message to your number
2. Twilio/Meta forwards it to your webhook endpoint
3. Your webhook calls the same `/api/chat` endpoint the React app uses
4. The agent processes the message and returns a response
5. Your webhook sends the reply back through Twilio/Meta
6. Options appear as a numbered list (WhatsApp doesn't support buttons in regular messages)

---

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Health check |
| `POST` | `/api/session` | Create chat session |
| `GET` | `/api/session/{id}` | Get session state |
| `DELETE` | `/api/session/{id}` | Delete session |
| `POST` | `/api/chat` | Send message → response |
| `POST` | `/api/language` | Set session language |
| `GET` | `/api/languages` | List supported languages |
| `GET` | `/api/specialities` | List specialities |
| `GET` | `/api/doctors` | List all doctors |
| `GET` | `/api/doctors/{spec}` | By speciality |
| `GET` | `/api/booking/{id}` | Booking details |
| `GET` | `/api/booking/{id}/ics` | Download .ics |
| `POST` | `/api/webhooks/whatsapp/twilio` | Twilio webhook |
| `GET` | `/api/webhooks/whatsapp/meta` | Meta verification |
| `POST` | `/api/webhooks/whatsapp/meta` | Meta webhook |

---

## Multilingual Support

**7 languages:** English · Yoruba · Hausa · Igbo · Pidgin English · French · Portuguese

Set via the UI language picker, Telegram `/language` command, or the API:

```bash
curl -X POST http://localhost:8000/api/language \
  -H "Content-Type: application/json" \
  -d '{"session_id": "...", "language": "yo"}'
```

---

## Hosting & Deployment

### Why not Vercel?

Vercel is serverless — each request runs in an isolated function that dies after responding. This project needs a persistent process for LangGraph's in-memory state, SQLite, and webhook connections. Vercel would only work for the static frontend, not the backend.

### Recommended: Railway

[Railway](https://railway.app) runs your Dockerfile as a persistent container with free tier, custom domains, and environment variable management.

**Step 1:** Create a Railway account and install the CLI:
```bash
npm i -g @railway/cli
railway login
```

**Step 2:** Create a project from your repo:
```bash
cd careplus
railway init
railway link  # link to your GitHub repo
```

**Step 3:** Set environment variables in the Railway dashboard:
```
ANTHROPIC_API_KEY=sk-ant-xxxxx
PORT=8000
```
Plus any Telegram/WhatsApp keys you need.

**Step 4:** Deploy:
```bash
railway up
```

Railway will detect the `Dockerfile`, build the React frontend, bundle it into the Python image, and serve everything from one container. The `railway.toml` configures the health check endpoint.

**Step 5:** Set your custom domain in Railway dashboard and update your WhatsApp webhook URLs to use it.

### Alternative hosts

| Host | Good for | Notes |
|---|---|---|
| **Render** | Free tier, auto-deploys from GitHub | Similar to Railway, slightly slower cold starts |
| **Fly.io** | Edge deployment, global regions | Great for low-latency in multiple regions |
| **DigitalOcean App Platform** | Simple container hosting | $5/mo, good for production |
| **VPS (Hetzner, DigitalOcean)** | Full control | Cheapest at scale, you manage everything |

### Docker (any host)

```bash
# Build
docker build -t careplus .

# Run
docker run -p 8000:8000 \
  -e ANTHROPIC_API_KEY=sk-ant-xxxxx \
  -e PORT=8000 \
  careplus
```

---

## CI/CD – GitHub Actions

The project includes two workflows in `.github/workflows/`:

### `ci.yml` – Runs on every push and PR

```
lint          → Ruff linter + formatter check
test-backend  → pytest (skips LLM tests, no API key needed)
test-llm      → LLM integration tests (main branch only, needs ANTHROPIC_API_KEY secret)
build-frontend → npm ci + build, uploads dist/ as artifact
```

### `deploy.yml` – Runs on push to main

Deploys to Railway using `railway up`. Requires a `RAILWAY_TOKEN` secret.

### Setting up secrets

Go to your GitHub repo → Settings → Secrets and variables → Actions → New repository secret:

| Secret | Where to get it |
|---|---|
| `ANTHROPIC_API_KEY` | [console.anthropic.com](https://console.anthropic.com) |
| `RAILWAY_TOKEN` | Railway dashboard → Project → Settings → Tokens → Create |

### Running locally

```bash
# Same checks CI runs
uv run ruff check .
uv run ruff format --check .
uv run pytest -m "not llm" -v
cd frontend && npm run build
```

---

## Production Checklist

- [ ] Set `allow_origins` in CORS middleware to your actual domain
- [ ] Replace in-memory sessions dict with Redis
- [ ] Set up HTTPS (required for PWA install and service workers)
- [ ] Generate PWA icons: `python frontend/generate_icons.py`
- [ ] Wire real notification providers (SendGrid / Twilio)
- [ ] Set up WhatsApp webhook URL to your deployed domain
- [ ] Apply for WhatsApp Business verification if using Meta
- [ ] Set `WHATSAPP_VERIFY_TOKEN` to a strong random value
- [ ] Add `ANTHROPIC_API_KEY` and `RAILWAY_TOKEN` to GitHub secrets

---

## License

MIT

