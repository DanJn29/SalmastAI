# Salmast Telegram Sales Assistant MVP

Minimal production-style FastAPI backend for a Telegram-first AI sales assistant for Salmast, a furniture store in Armenia.

## Folder structure

```text
app/
  api/routes/
  core/
  domain/
  llm/
  models/
  repositories/
  schemas/
  services/
  scripts/
  main.py
alembic/
  versions/
tests/
.env.example
alembic.ini
requirements.txt
README.md
```

## What this MVP does

- Receives Telegram webhook updates in FastAPI.
- Normalizes Telegram messages before they reach business logic.
- Stores users, conversations, messages, handoff events, and store profile data in PostgreSQL.
- Uses Redis only for duplicate update suppression and short-lived stage cache.
- Calls Ollama through an abstraction layer and validates strict JSON output with Pydantic.
- Enforces sales rules in backend logic:
  - brief and polite replies
  - no exact prices
  - no fake stock promises
  - push toward a store visit only after clear need discovery
  - optional handoff to a manager group in Telegram

## Dependencies

Install Python packages with:

```bash
pip install -r requirements.txt
```

Main libraries:

- `fastapi`
- `uvicorn`
- `sqlalchemy`
- `alembic`
- `asyncpg`
- `psycopg[binary]`
- `redis`
- `pydantic`
- `pydantic-settings`
- `httpx`
- `pytest`

## Setup

1. Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. Copy environment settings:

```bash
cp .env.example .env
```

3. Edit `.env` and fill in:

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_WEBHOOK_SECRET`
- `TELEGRAM_MANAGER_CHAT_ID` if you want manager handoff notifications

## PostgreSQL setup

Example on macOS with Homebrew:

```bash
brew install postgresql@16
brew services start postgresql@16
createdb salmast_ai
```

If your local PostgreSQL credentials differ, update `DATABASE_URL` in `.env`.

## Redis setup

Example on macOS with Homebrew:

```bash
brew install redis
redis-server
```

## Migration instructions

Run the initial schema:

```bash
alembic upgrade head
```

## Seed the store profile

The runtime reads store facts from PostgreSQL. Seed or update the single active profile from `.env`:

```bash
python -m app.scripts.seed_store_profile
```

## How to run Ollama

Install and start Ollama:

```bash
brew install ollama
ollama serve
ollama pull qwen2.5:3b
```

If Ollama is already running in another terminal, only the `pull` command is needed once.

## How to run FastAPI

Start the app:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Health check:

```bash
curl http://localhost:8000/api/v1/health
```

## How to expose the webhook publicly for Telegram

Example with ngrok:

```bash
brew install ngrok
ngrok http 8000
```

Copy the public HTTPS URL from ngrok, for example:

```text
https://abcd-12-34-56-78.ngrok-free.app
```

## How to register the Telegram webhook

Use the public URL plus the webhook path:

```bash
export BOT_TOKEN="your_telegram_bot_token"
export WEBHOOK_URL="https://abcd-12-34-56-78.ngrok-free.app/api/v1/telegram/webhook"
export WEBHOOK_SECRET="change_me"
```

Register:

```bash
curl -X POST "https://api.telegram.org/bot${BOT_TOKEN}/setWebhook" \
  -H "Content-Type: application/json" \
  -d "{\"url\":\"${WEBHOOK_URL}\",\"secret_token\":\"${WEBHOOK_SECRET}\"}"
```

Verify:

```bash
curl "https://api.telegram.org/bot${BOT_TOKEN}/getWebhookInfo"
```

## Local testing instructions

Run tests:

```bash
pytest
```

Manual local smoke test without Telegram:

```bash
curl -X POST http://localhost:8000/api/v1/telegram/webhook \
  -H "Content-Type: application/json" \
  -H "X-Telegram-Bot-Api-Secret-Token: change_me" \
  -d '{
    "update_id": 10001,
    "message": {
      "message_id": 1,
      "from": {
        "id": 501,
        "first_name": "Anna",
        "username": "anna"
      },
      "chat": {
        "id": 501,
        "type": "private"
      },
      "text": "I need a sofa for a small apartment"
    }
  }'
```

## End-to-end Telegram bot test

1. Start PostgreSQL, Redis, and Ollama.
2. Run `alembic upgrade head`.
3. Run `python -m app.scripts.seed_store_profile`.
4. Start FastAPI with Uvicorn.
5. Expose port `8000` with `ngrok http 8000`.
6. Register the Telegram webhook with the ngrok HTTPS URL.
7. Open Telegram and send a message to your bot.
8. Verify:
   - the bot replies in chat
   - messages are saved in PostgreSQL
   - repeated webhook deliveries with the same `update_id` are ignored
   - if you ask for a manager, the user is reassured and the manager group receives a summary

## How to later add `OpenAIProvider`

You do not need to change conversation logic.

1. Add `app/llm/openai.py` implementing `BaseLLMProvider`.
2. Reuse the same `LLMRequest -> LLMReply` contract.
3. Register the provider in `app/llm/factory.py`.
4. Switch `LLM_PROVIDER=openai` in `.env`.

The conversation service already depends only on the provider abstraction, not on Ollama-specific code.
