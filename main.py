"""Web server with the two test endpoints. State is in memory until we add a database."""
import os, uuid
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from agent import Conversation
from demo import router
from tms_client import TMSClient, TMSError

app = FastAPI()
app.include_router(router)
clients, conversations = {}, {}   # one client per key, so the rate limit is shared

class Start(BaseModel):
    awb: str
    tms_api_key: str

class Message(BaseModel):
    text: str

def check_enabled():
    if os.getenv("ENABLE_EVAL") != "1":
        raise HTTPException(404)

@app.post("/api/eval/conversations")
def start(req: Start):
    check_enabled()
    tms = clients.setdefault(req.tms_api_key, TMSClient(req.tms_api_key))
    try:
        data = tms._request("GET", "/v1/ndr", params={"awb": req.awb})
    except TMSError:
        raise HTTPException(502, "TMS unavailable")
    found = data.get("data") or data.get("items") or data.get("events") or ([data] if "awb" in data else [])
    if not found:
        raise HTTPException(404, "No NDR for this AWB")
    cid = uuid.uuid4().hex
    conversations[cid] = Conversation(found[0], tms)
    return {"conversation_id": cid, "messages": [{"text": conversations[cid].opening()}]}

@app.post("/api/eval/conversations/{cid}/messages")
def message(cid: str, msg: Message):
    check_enabled()
    if cid not in conversations:
        raise HTTPException(404)
    answer = conversations[cid].reply(msg.text)
    return {"messages": [{"text": answer}] if answer else []}
