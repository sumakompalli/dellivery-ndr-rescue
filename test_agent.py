import datetime
import agent

class FakeTMS:
    def __init__(self): self.saved = []
    def write(self, ndr_id, awb, action, body): self.saved.append((action, body))

def chat(*messages):
    agent.today = lambda: datetime.date(2026, 12, 28)
    tms = FakeTMS()
    c = agent.Conversation({"ndr_id": "N", "awb": "A", "brand": "Plum", "customer": {},
                            "reason_code": "CUSTOMER_NOT_REACHABLE", "address": {}}, tms)
    for m in messages:
        c.reply(m)
    return c, tms

def test_negations_do_not_do_the_opposite():
    for text in ["please do not cancel my order", "I do not want to pay online, I will pay cash", "not tomorrow evening"]:
        assert chat(text)[0].pending is None, text

def test_yes_but_change_is_not_saved_yet():
    c, tms = chat("tomorrow afternoon", "yes but make it morning")
    assert tms.saved == [] and c.pending[1]["slot"] == "morning"

def test_new_day_after_rejected_day():
    assert chat("kal nahi, parso shaam")[0].pending[1]["date"] == "2026-12-30"
