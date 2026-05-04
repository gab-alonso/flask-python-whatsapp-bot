import hmac
import hashlib
import json
import pytest
from unittest.mock import patch, MagicMock

# Set env vars before importing app
import os
os.environ.setdefault("OPENAI_API_KEY", "test-key")
os.environ.setdefault("OPENAI_ASSISTANT_ID", "asst_test")
os.environ.setdefault("META_ACCESS_TOKEN", "test-token")
os.environ.setdefault("META_VERIFY_TOKEN", "test-verify")
os.environ.setdefault("PHONE_NUMBER_ID", "123456")
os.environ.setdefault("APP_SECRET", "test-app-secret")


@pytest.fixture()
def client():
    with patch("services.openai_service.openai_client"):
        from main import app
        app.config["TESTING"] = True
        with app.test_client() as c:
            yield c


def _make_signature(payload: bytes, secret: str = "test-app-secret") -> str:
    return "sha256=" + hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()


def _webhook_payload(message_text="hello", message_id="msg_001", phone="+1234567890"):
    return json.dumps({
        "entry": [{
            "changes": [{
                "value": {
                    "messages": [{
                        "id": message_id,
                        "from": phone,
                        "type": "text",
                        "text": {"body": message_text}
                    }]
                }
            }]
        }]
    }).encode()


def test_webhook_rejects_missing_signature(client):
    payload = _webhook_payload()
    resp = client.post("/webhook", data=payload, content_type="application/json")
    assert resp.status_code == 403


def test_webhook_rejects_wrong_signature(client):
    payload = _webhook_payload()
    sig = _make_signature(payload, secret="wrong-secret")
    resp = client.post(
        "/webhook", data=payload, content_type="application/json",
        headers={"X-Hub-Signature-256": sig}
    )
    assert resp.status_code == 403


def test_webhook_accepts_valid_signature(client):
    payload = _webhook_payload()
    sig = _make_signature(payload)
    with patch("main.threading.Thread") as mock_thread:
        mock_thread.return_value = MagicMock()
        resp = client.post(
            "/webhook", data=payload, content_type="application/json",
            headers={"X-Hub-Signature-256": sig}
        )
    assert resp.status_code == 200


def test_webhook_deduplicates_messages(client):
    payload = _webhook_payload(message_id="msg_dup")
    sig = _make_signature(payload)
    headers = {"X-Hub-Signature-256": sig}

    with patch("main.threading.Thread") as mock_thread:
        mock_thread.return_value = MagicMock()
        # First request — should spawn thread
        client.post("/webhook", data=payload, content_type="application/json", headers=headers)
        first_call_count = mock_thread.call_count

        # Second request same message_id — should NOT spawn thread
        client.post("/webhook", data=payload, content_type="application/json", headers=headers)
        second_call_count = mock_thread.call_count

    assert first_call_count == 1
    assert second_call_count == 1  # no new threads spawned


def test_webhook_different_message_ids_both_processed(client):
    payload_1 = _webhook_payload(message_id="msg_two_ids_001")
    payload_2 = _webhook_payload(message_id="msg_two_ids_002")
    sig_1 = _make_signature(payload_1)
    sig_2 = _make_signature(payload_2)

    with patch("main.threading.Thread") as mock_thread:
        mock_thread.return_value = MagicMock()
        client.post("/webhook", data=payload_1, content_type="application/json",
                    headers={"X-Hub-Signature-256": sig_1})
        client.post("/webhook", data=payload_2, content_type="application/json",
                    headers={"X-Hub-Signature-256": sig_2})

    assert mock_thread.call_count == 2


def test_webhook_returns_200_immediately(client):
    """Verify 200 returned and thread.start() called with correct target."""
    payload = _webhook_payload(message_id="msg_async")
    sig = _make_signature(payload)

    with patch("main.threading.Thread") as mock_thread:
        mock_instance = MagicMock()
        mock_thread.return_value = mock_instance
        resp = client.post(
            "/webhook", data=payload, content_type="application/json",
            headers={"X-Hub-Signature-256": sig}
        )

    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok"}
    mock_instance.start.assert_called_once()
    from services.openai_service import process_message
    mock_thread.assert_called_once_with(target=process_message, args=("+1234567890", "hello"))
