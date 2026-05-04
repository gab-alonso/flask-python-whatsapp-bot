#!/usr/bin/env python3
"""
One-time script: uploads docs/ to OpenAI and wires file_search to the assistant.

Usage:
    python ingest.py  (must be run from project root)

Supported formats: .pdf .txt .docx .md .html .csv .json

After running, add the printed OPENAI_VECTOR_STORE_ID value to your .env file.
Re-run whenever documents in docs/ change. Each re-run uploads new file objects
and creates a new vector store — previous ones are abandoned in your OpenAI account
and continue to accrue storage costs. Clean up old vector stores and files via the
OpenAI dashboard if re-running frequently.
"""
from pathlib import Path
from openai import OpenAI
from decouple import config

DOCS_DIR = Path("docs")
SUPPORTED = {".pdf", ".txt", ".docx", ".md", ".html", ".csv", ".json"}

client = OpenAI(api_key=config("OPENAI_API_KEY"))
ASSISTANT_ID: str = config("OPENAI_ASSISTANT_ID")


def get_doc_files() -> list[Path]:
    files = [f for f in DOCS_DIR.iterdir() if f.is_file() and f.suffix.lower() in SUPPORTED]
    if not files:
        print(f"No supported files found in {DOCS_DIR}/")
    return files


def create_vector_store(files: list[Path]) -> str:
    print(f"Creating vector store with {len(files)} files...")
    for f in files:
        print(f"  {f.name}")
    store = client.vector_stores.create(name="whatsapp-bot-knowledge-base")
    batch = client.vector_stores.file_batches.upload_and_poll(
        vector_store_id=store.id,
        files=[open(f, "rb") for f in files],
    )
    print(f"File counts: {batch.file_counts}")
    print(f"Vector store ready: {store.id}")
    return store.id


def attach_to_assistant(vector_store_id: str) -> None:
    print(f"Attaching to assistant {ASSISTANT_ID}...")
    client.beta.assistants.update(
        ASSISTANT_ID,
        tools=[{"type": "file_search"}],
        tool_resources={"file_search": {"vector_store_ids": [vector_store_id]}},
    )
    print("Attached.")


if __name__ == "__main__":
    doc_files = get_doc_files()
    if not doc_files:
        raise SystemExit(1)
    vs_id = create_vector_store(doc_files)
    attach_to_assistant(vs_id)
    print(f"\nAdd to .env:\nOPENAI_VECTOR_STORE_ID={vs_id}")
