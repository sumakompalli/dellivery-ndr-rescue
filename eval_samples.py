"""Run the sample chats against a fake TMS. Usage: python eval_samples.py FILE"""
import datetime, json, sys
import agent
from agent import Conversation

agent.today = lambda: datetime.date(2026, 12, 28)   # a Monday, so results do not depend on the run date

class FakeTMS:
    def __init__(self): self.writes = []
    def write(self, ndr_id, awb, action, body): self.writes.append((action, body))
    def _request(self, *a, **k): return {"serviceable": True}

NAMES = {"address_update": "address", "prepaid": "payment-mode", "reattempt": "reattempt",
         "rto": "rto", "opt_out": "opt-out"}
total = right = skipped = 0
for line in open(sys.argv[1], encoding="utf-8"):
    s = json.loads(line)
    if s["gold"]["action"] == "no_reply":
        skipped += 1
        continue
    tms = FakeTMS()
    chat = Conversation({"ndr_id": "N", "awb": "A", "brand": s["brand"], "reason_code": s["reason_code"],
                         "customer": {"preferred_language": s["language"]}, "address": {"city": s["city"]}}, tms)
    for turn in s["customer_turns"]:
        chat.reply(turn)
    expected = NAMES.get(s["gold"]["action"])
    got = tms.writes[0][0] if tms.writes else None
    total += 1
    right += got == expected
print(f"Right action: {right}/{total} (skipped {skipped} no-reply chats)")
