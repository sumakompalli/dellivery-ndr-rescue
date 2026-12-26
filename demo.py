"""Browser chat for demos. Uses a pretend TMS, so nothing real is changed."""
import uuid
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from agent import Conversation

router = APIRouter()
chats = {}

class FakeTMS:
    def __init__(self): self.saved = []
    def write(self, ndr_id, awb, action, body): self.saved.append({"action": action, **body})
    def _request(self, *args, **kwargs): return {"serviceable": True}

class Start(BaseModel):
    reason: str = "CUSTOMER_NOT_REACHABLE"
    language: str = "en"

class Message(BaseModel):
    text: str

@router.get("/")
def page():
    return FileResponse("chat.html")

@router.post("/api/demo/start")
def start(req: Start):
    if req.reason not in ("CUSTOMER_NOT_REACHABLE", "ADDRESS_ISSUE", "CUSTOMER_REFUSED",
                          "FUTURE_DELIVERY_REQUESTED", "COD_NOT_READY") or req.language not in ("en", "hinglish", "hi", "ta"):
        raise HTTPException(422, "Unknown reason or language")
    ndr = {"ndr_id": "DEMO", "awb": "DEMO", "brand": "Plum", "reason_code": req.reason,
           "customer": {"preferred_language": req.language}, "address": {"city": "Mumbai"}}
    cid = uuid.uuid4().hex
    chats[cid] = Conversation(ndr, FakeTMS())
    return {"id": cid, "text": chats[cid].opening()}

@router.post("/api/demo/{cid}")
def message(cid: str, msg: Message):
    if cid not in chats:
        raise HTTPException(404)
    chat = chats[cid]
    return {"text": chat.reply(msg.text), "saved": chat.tms.saved}
