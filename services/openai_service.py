from openai import OpenAI
from decouple import config
import logging
from services.whatsapp_service import send_whatsapp_message
from services.db import get_thread, save_thread, delete_thread

openai_client = OpenAI(api_key=str(config("OPENAI_API_KEY")))
ASSISTANT_ID = config("OPENAI_ASSISTANT_ID", default=None)
logger = logging.getLogger(__name__)


def process_message(user_phone: str, message_text: str) -> None:
    try:
        thread_id = get_thread(user_phone)
        if not thread_id:
            thread = openai_client.beta.threads.create()
            thread_id = thread.id
            save_thread(user_phone, thread_id)

        openai_client.beta.threads.messages.create(
            thread_id=thread_id,
            role="user",
            content=message_text,
        )

        run = openai_client.beta.threads.runs.create(
            thread_id=thread_id,
            assistant_id=ASSISTANT_ID,
        )

        while run.status in ["queued", "in_progress"]:
            run = openai_client.beta.threads.runs.retrieve(
                thread_id=thread_id, run_id=run.id
            )

        if run.status == "completed":
            messages = openai_client.beta.threads.messages.list(thread_id=thread_id)
            response_text = messages.data[0].content[0].text.value
            send_whatsapp_message(user_phone, response_text)
            print(f"\n\nOpenAI response: {response_text}\n\n")
        else:
            logger.error(f"Run failed with status: {run.status}")
            send_whatsapp_message(user_phone, "Sorry, I encountered an error.")

    except Exception as e:
        logger.error(f"Error processing message: {e}")
        send_whatsapp_message(user_phone, "Sorry, I encountered an error.")


def reset_conversation(user_phone: str) -> None:
    delete_thread(user_phone)
