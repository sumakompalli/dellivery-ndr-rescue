"""Web server with eval hooks, demo chat, and ops console."""
import os
from pathlib import Path
import time
import uuid
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from agent import Conversation
from demo import router, chats as conversations
from tms_client import TMSClient, TMSError

app = FastAPI()
app.include_router(router)
clients, meta = {}, {}


class Start(BaseModel):
    awb: str
    tms_api_key: str


class Message(BaseModel):
    text: str
    language: str | None = None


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
    conv = Conversation(found[0], tms)
    conversations[cid] = conv
    meta[cid] = {"started_at": time.time(), "resolved_at": None}
    return {"conversation_id": cid, "messages": [{"text": conv.opening()}]}


@app.post("/api/eval/conversations/{cid}/messages")
def message(cid: str, msg: Message):
    check_enabled()
    if cid not in conversations:
        raise HTTPException(404)
    conv = conversations[cid]
    answer = conv.reply(msg.text, lang=msg.language)
    if conv.saved and meta[cid]["resolved_at"] is None:
        meta[cid]["resolved_at"] = time.time()
    return {"messages": [{"text": answer}] if answer else []}


@app.get("/ops")
def ops_page():
    return FileResponse(Path(__file__).resolve().parent / "ops.html")


@app.get("/api/ops/conversations")
def ops_list(status: str | None = None):
    rows = []
    durations = []
    for cid, conv in conversations.items():
        st = conv.bookingState["status"]
        if status and st != status:
            continue
        m = meta.get(cid, {})
        elapsed = (m["resolved_at"] - m["started_at"]) if m.get("resolved_at") and m.get("started_at") else None
        if elapsed is not None:
            durations.append(elapsed)
        rows.append({
            "id": cid,
            "awb": conv.ndr.get("awb"),
            "brand": conv.ndr.get("brand"),
            "reason": conv.bookingState["scenario"],
            "status": st,
            "human_takeover": conv.human_takeover,
            "reminded": conv.reminded,
            "bookingState": conv.bookingState,
            "timeline": conv.timeline,
        })
    total = len(conversations)
    resolved = sum(1 for c in conversations.values() if c.saved)
    return {
        "metrics": {
            "contacted": total,
            "resolved": resolved,
            "rescued_pct": round((resolved / total * 100), 1) if total else 0.0,
            "avg_resolve_sec": round(sum(durations) / len(durations), 1) if durations else 0.0,
        },
        "items": rows,
    }


@app.post("/api/ops/conversations/{cid}/reminder")
def ops_reminder(cid: str):
    if cid not in conversations:
        raise HTTPException(404)
    msg = conversations[cid].send_reminder()
    return {"sent": msg is not None, "message": msg}


@app.post("/api/ops/conversations/{cid}/takeover")
def ops_takeover(cid: str):
    if cid not in conversations:
        raise HTTPException(404)
    conv = conversations[cid]
    if not conv.human_takeover:
        conv.human_takeover = True
        conv.closed = True
        conv.pending = None
        conv.log_event("human_takeover", "Ops agent took over")
    return {"ok": True}