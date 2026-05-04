# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Run dev server (port 5000)
.venv/bin/python main.py

# Production
gunicorn -w 4 main:app

# Format
black .

# Run tests
.venv/bin/python -m pytest tests/ -v

# Ingest docs into OpenAI vector store (one-time, re-run when docs change)
.venv/bin/python ingest.py
```

## Architecture

Flask webhook server bridging Meta WhatsApp Business API and OpenAI Assistants API with RAG via file_search.

**Flow:** WhatsApp user → Meta POST `/webhook` → verify HMAC signature → dedup check → spawn thread → OpenAI Assistant (file_search + vector store) → reply via WhatsApp API

### Routes (`main.py`)
- `GET /webhook` — Meta webhook verification (token handshake)
- `POST /webhook` — HMAC-SHA256 signature verification, message deduplication, async dispatch via daemon threads; supports "reset" command

### Services
- `services/openai_service.py` — OpenAI Assistants API; per-user thread management via SQLite; polls for run completion
- `services/whatsapp_service.py` — Meta Graph API; sends text messages back to user
- `services/db.py` — SQLite layer (`threads.db`); thread persistence (`user_threads` table) and message deduplication (`processed_messages` table with 24h TTL)

### Other
- `ingest.py` — One-time CLI script: uploads docs from `docs/` to OpenAI, creates vector store, attaches to assistant with file_search
- `models/whatsapp.py` — Pydantic `WhatsAppMessage` model (defined but not used in main flow)

## Key Constraints

**Async dispatch:** POST webhook returns 200 immediately, processes message in a daemon thread. Meta retries if it doesn't get 200 fast — dedup prevents double-processing.

**SQLite persistence:** `threads.db` stores phone→thread_id mapping and processed message IDs. Persists across restarts. Single-process safe (WAL mode). Not suitable for multi-worker without external DB.

**OpenAI Assistants API (not chat completions):** Requires a pre-configured assistant via `OPENAI_ASSISTANT_ID` with file_search tool and vector store attached. Thread/run model — runs must be polled to completion.

**Meta token expiry:** `META_ACCESS_TOKEN` expires every 24h for development tokens. Production needs a system user token with `whatsapp_business_messaging` permission.

**Webhook security:** HMAC-SHA256 signature verification using `APP_SECRET`. All POST requests without valid signature are rejected with 403.

## Environment Variables

```
OPENAI_API_KEY
OPENAI_ASSISTANT_ID       # Pre-created assistant with file_search + vector store
META_ACCESS_TOKEN         # Expires every 24h (dev) — use system user token in prod
META_VERIFY_TOKEN         # Arbitrary string matching webhook config in Meta console
PHONE_NUMBER_ID           # Meta Business phone number ID
APP_SECRET                # Meta app secret — used for webhook signature verification
```

## Unused Dependencies

`sqlalchemy`, `httpx`, and `python-multipart` are in `requirements.txt` but not used.
