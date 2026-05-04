# WhatsApp AI Chatbot (RAG-based)

An AI-powered WhatsApp chatbot that answers questions using a custom knowledge base. Built with Python, Flask, Meta's WhatsApp Cloud API, and OpenAI's Assistants API with retrieval-augmented generation (RAG).

## What It Does

Users message the bot on WhatsApp and receive AI-generated responses grounded in uploaded documents (PDFs, text files, etc.). The bot maintains conversation history across sessions and uses a vector store to retrieve relevant context before generating each response.

## Architecture

```
WhatsApp User
    │
    ▼
Meta Cloud API ──POST──▶ Flask Webhook (/webhook)
                              │
                              ├─ Verify HMAC-SHA256 signature
                              ├─ Deduplicate by message ID
                              ├─ Return 200 immediately
                              │
                              └─ Background Thread
                                    │
                                    ├─ Load/create conversation thread (SQLite)
                                    ├─ Send message to OpenAI Assistant
                                    │     └─ file_search retrieves from vector store
                                    ├─ Poll for completion
                                    └─ Send response back via WhatsApp API
```

### Key Design Decisions

- **Webhook security**: Every incoming request is verified against Meta's HMAC-SHA256 signature using the app secret before any processing occurs, preventing unauthorized access.
- **Async message handling**: The webhook returns `200 OK` immediately and processes messages in background threads. This satisfies Meta's fast-acknowledgment requirement and prevents retry storms.
- **Message deduplication**: Processed message IDs are tracked in SQLite with a 24-hour TTL. Meta retries on slow responses are silently dropped, preventing duplicate replies.
- **Persistent conversation context**: User-to-thread mappings are stored in SQLite (WAL mode), so conversation history survives server restarts without requiring an external database.
- **RAG via OpenAI file search**: Documents are uploaded to an OpenAI vector store and attached to the assistant. The assistant automatically retrieves relevant document chunks as context for each response, grounding answers in the knowledge base rather than relying solely on training data.

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Web framework | Flask |
| AI / LLM | OpenAI Assistants API (GPT-4) |
| RAG | OpenAI Vector Stores + file_search |
| Messaging | Meta WhatsApp Cloud API |
| Persistence | SQLite (stdlib) |
| Async | Python threading (stdlib) |
| Testing | pytest (15 tests) |

## Project Structure

```
├── main.py                    # Flask app, webhook handlers, signature verification
├── ingest.py                  # One-time script to upload docs and create vector store
├── services/
│   ├── openai_service.py      # OpenAI Assistants API integration
│   ├── whatsapp_service.py    # Meta Graph API message sending
│   └── db.py                  # SQLite persistence layer
├── tests/
│   ├── conftest.py            # Shared test fixtures
│   ├── test_db.py             # DB operation tests (9 tests)
│   └── test_webhook.py        # Webhook security + dedup tests (6 tests)
└── docs/                      # Knowledge base documents (PDF, txt, docx, etc.)
```

## Setup

### Prerequisites

- Python 3.10+
- A Meta Developer account with a WhatsApp Business app
- An OpenAI API key with an Assistants-enabled account
- ngrok (or similar) for local development

### Installation

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Configuration

Create a `.env` file:

```env
OPENAI_API_KEY=sk-...
OPENAI_ASSISTANT_ID=asst_...

META_ACCESS_TOKEN=...        # Generate from Meta Developer Console
META_VERIFY_TOKEN=...        # Any string — must match webhook config in Meta
PHONE_NUMBER_ID=...          # From Meta WhatsApp API Setup
APP_SECRET=...               # From Meta App Settings > Basic
```

### Ingest Documents

Place your documents in `docs/` (supports PDF, txt, docx, md, html, csv, json), then:

```bash
python ingest.py
```

This uploads files to OpenAI, creates a vector store, and attaches it to your assistant.

### Run

```bash
# Start ngrok tunnel
ngrok http --url=your-domain.ngrok-free.app 5000

# Start the bot
python main.py
```

Configure the webhook URL in Meta Developer Console > WhatsApp > Configuration as `https://your-domain.ngrok-free.app/webhook`.

### Tests

```bash
pytest tests/ -v
```
