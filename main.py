import hmac
import hashlib
import logging
import threading
from flask import Flask, request, jsonify
from decouple import config
from services.openai_service import process_message, reset_conversation
from services.whatsapp_service import send_whatsapp_message
from services.db import is_duplicate_message, init_db

app = Flask(__name__)
logger = logging.getLogger(__name__)

init_db()

_APP_SECRET: str = config("APP_SECRET")


def _verify_signature(payload: bytes, signature: str) -> bool:
    expected = "sha256=" + hmac.new(
        _APP_SECRET.encode(), payload, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(signature, expected)


@app.route("/webhook", methods=["GET"])
def verify_webhook():
    params = request.args

    print("=== WEBHOOK VERIFICATION DEBUG ===")
    print(f"All query params: {dict(params)}")
    print(f"Request URL: {request.url}")
    print(f"Request method: {request.method}")

    received_token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")
    mode = params.get("hub.mode")

    print(f"Received token: '{received_token}'")
    print(f"Challenge: '{challenge}'")
    print(f"Mode: '{mode}'")

    our_verify_token = config("META_VERIFY_TOKEN")
    print(f"Our stored token: '{our_verify_token}'")
    print(f"Tokens match: {received_token == our_verify_token}")
    print("===================================")

    if not received_token or not challenge:
        print("ERROR: Missing required parameters")
        return jsonify({"error": "Missing required parameters"}), 400

    if received_token != our_verify_token:
        print("ERROR: Token mismatch")
        return jsonify({"error": "Invalid verify token"}), 403

    print(f"SUCCESS: Returning challenge: {challenge}")
    return challenge, 200


@app.route("/webhook", methods=["POST"])
def handle_whatsapp_webhook():
    payload = request.get_data()
    signature = request.headers.get("X-Hub-Signature-256", "")

    if not _verify_signature(payload, signature):
        return jsonify({"error": "Invalid signature"}), 403

    data = request.get_json()

    try:
        value = data["entry"][0]["changes"][0]["value"]

        if "messages" in value:
            for message in value["messages"]:
                if message.get("type") == "text":
                    message_id = message["id"]
                    user_phone = message["from"]
                    message_text = message["text"]["body"]

                    if is_duplicate_message(message_id):
                        logger.debug(f"Duplicate message {message_id}, skipping")
                        continue

                    print(f"\n{'=' * 79}\n\nMessage: {message_text}")

                    if message_text.lower() == "reset":
                        reset_conversation(user_phone)
                        send_whatsapp_message(user_phone, "Conversation history cleared.")
                        print(f"\n\nINFO: Conversation history cleared.\n\n{'=' * 79}\n")
                    else:
                        t = threading.Thread(
                            target=process_message, args=(user_phone, message_text)
                        )
                        t.daemon = True
                        t.start()

        elif "statuses" in value:
            logger.debug("Ignoring status update webhook")
        else:
            logger.warning(f"Unknown webhook type with fields: {list(value.keys())}")

    except KeyError as e:
        logger.error(f"Missing required field in webhook: {e}")
    except IndexError as e:
        logger.error(f"Unexpected webhook array structure: {e}")
    except Exception as e:
        logger.error(f"Unexpected error processing webhook: {e}")

    return jsonify({"status": "ok"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
