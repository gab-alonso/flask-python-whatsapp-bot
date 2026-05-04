import requests
from decouple import config


def send_whatsapp_message(to_phone: str, message_text: str):
    url = f"https://graph.facebook.com/v23.0/{config('PHONE_NUMBER_ID')}/messages"
    
    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual", 
        "to": to_phone,
        "type": "text",
        "text": {"body": message_text}
    }
    
    headers = {
        "Authorization": f"Bearer {config('META_ACCESS_TOKEN')}",
        "Content-Type": "application/json"
    }
    
    response = requests.post(url, json=payload, headers=headers)
    return response.json()