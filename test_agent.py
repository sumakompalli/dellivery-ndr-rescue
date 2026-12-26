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

def test_number_and_note_are_saved():
    c, tms = chat("day after tomorrow afternoon, call my alternate number 9876543210, leave at gate", "yes")
    note = tms.saved[0][1]["note"]
    assert "9876543210" in note and "leave at gate" in note

def test_questions_and_changes_after_booking():
    c, tms = chat("tomorrow afternoon", "yes", "what time is it?", "ok thanks")
    assert len(tms.saved) == 1 and not c.closed
    c.reply("change to evening"); c.reply("yes")
    assert tms.saved[1][1]["slot"] == "evening" and tms.saved[1][1]["date"] == tms.saved[0][1]["date"]

def test_address_change_is_explained():
    c, tms = chat()
    assert "cannot change the address" in c.reply("I want to change my address")

def test_stop_in_other_words():
    for text in ["please stop messaging me", "message mat karo", "dont message me again"]:
        c, tms = chat(text)
        assert c.closed and tms.saved[0][0] == "opt-out", text

def test_free_time_is_not_a_discount_request():
    assert chat("I am free tomorrow evening")[0].pending

def test_other_ways_of_saying_yes():
    for word in ["sahi hai", "सही है", "சரி", "confirm", "sure"]:
        assert len(chat("tomorrow afternoon", word)[1].saved) == 1, word

def test_reschedule_asked_as_a_question():
    c, _ = chat("tomorrow afternoon", "yes", "can you come day after tomorrow evening?")
    assert c.pending[1]["slot"] == "evening"
