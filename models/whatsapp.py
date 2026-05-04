# Pydantic models
from pydantic import BaseModel

class WhatsAppMessage(BaseModel):
    from_number: str
    message_body: str
    timestamp: int