"""One conversation: understand the reply, confirm it, then write to the TMS."""
import datetime as dt
import re
from tms_client import TMSError

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

ABUSE = r"idiot|useless|go to hell|pagal|bekaar|worst|बेकार|பயனற்ற"
STOP = r"^\W*stop\b|unsubscribe|stop (messag|send|text|contact)|(don'?t|do not) (message|text|contact)|message (mat|band)|संदेश बंद|मैसेज (बंद|मत)|செய்திகளை நிறுத்து|செய்தி வேண்டாம்|மெசேஜ் வேண்டாம்"
PROMISE = r"discount|refund|cashback|free (delivery|shipping)|for free|छूट|தள்ளுபடி"
PREPAID = r"\b(online|upi|prepaid|pay online)\b|ऑनलाइन|ஆன்லைன"
RTO = r"never ordered|cancel|don'?t want|return it|order hi nahi|nahi chahiye|wapas|नहीं चाहिए|नहीं किया|रद्द|வேண்டாம்|ரத்து|செய்யவில்லை"
YES = r"^\W*(yes|yeah|haan|ha|ok|okay|correct|confirm(ed)?|sure|sahi|theek)\b|^\W*(हाँ|सही|ठीक|ஆம்|சரி)"
NOT_RTO = r"(don'?t|do not|not to) (cancel|return)|(cancel|return|wapas) (mat|nahi)\b"
NOT_PREPAID = r"(not|don'?t)( want to)?( pay)? online|online nahi|(will|i'll) pay (by |in )?cash"
NOT_DAY = r"(\bnot|don'?t come|do not come) (today|tomorrow|day after tomorrow)( (morning|afternoon|evening))?|\b(aaj|kal|parso) nahi\b"
NO = r"^\W*(no|nahi|wrong|change details|details badlo|विवरण बदलें|விவரங்களை மாற்று|नहीं|இல்லை)\W*$"
PHONE = r"(?<!\d)(?:\+?91[ -]?)?([6-9]\d{4}[ -]?\d{5})(?!\d)"
NOTE = r"((?:leave|keep|hand)\b[^,.;]*\b(?:gate|guard|security|neighbou?r|door|reception)\b[^,.;]*|(?:call|ring)(?: me)? (?:before|when)\b[^,.;]*|[^,.;]*\b(?:gate|guard)\b[^,.;]*(?:de dena|de do|chhod|rakh)[^,.;]*)"
ADDRESS_CHANGE = r"(change|new|different|wrong|update).{0,25}address|address.{0,25}(change|galat|badal)|पता.{0,15}(बदल|गलत)|முகவரி.{0,15}(மாற்ற|தவறு)"
ASKING = r"\?|\bwhat\b|\bwhen\b|which|status|kab|kya|कब|क्या|எப்போது|என்ன"
OFF_TOPIC = r"match|score|phone batao|recommend|மேட்ச்|मैच"
DAYS = [(2, r"day after|\bparso|परसों|மறுநாள்"), (1, r"tomorrow|\bkal\b|कल|நாளை"), (0, r"\btoday\b|\baaj\b|आज|இன்று")]
SLOTS = {
    "morning": r"morning|subah|सुबह|காலை",
    "afternoon": r"afternoon|dopahar|दोपहर|மதியம்",
    "evening": r"evening|sha+m|शाम|மாலை",
}
LANGS = ["en", "hinglish", "hi", "ta"]


def today():
    return dt.datetime.now(IST).date()


def has(pattern, text):
    return re.search(pattern, text, re.I) is not None


def mask_pii(text: str) -> str:
    masked = re.sub(r"(?<!\d)(?:\+?91[ -]?)?[6-9]\d{4}[ -]?\d{5}(?!\d)", "[PHONE]", text)
    masked = re.sub(r"(?<!\d)\d{6}(?!\d)", "[PINCODE]", masked)
    return masked


TEXT = {
    "CUSTOMER_NOT_REACHABLE": [
        "We could not reach you for your {brand} order. Which day and time should we deliver?",
        "Aapke {brand} order ke liye aap se baat nahi ho payi. Kis din aur kis time deliver karein?",
        "आपके {brand} ऑर्डर के लिए हम आपसे संपर्क नहीं कर पाए। किस दिन और किस समय डिलीवर करें?",
        "உங்கள் {brand} ஆர்டருக்காக உங்களைத் தொடர்பு கொள்ள முடியவில்லை. எந்த நாள், எந்த நேரம் டெலிவரி செய்யலாம்?",
    ],
    "ADDRESS_ISSUE": [
        "The courier could not find your address for your {brand} order. Please send house number, area, landmark and pincode.",
        "{brand} order ka address nahi mila. House number, area, landmark aur pincode bhejiye.",
        "आपके {brand} ऑर्डर का पता नहीं मिला। मकान नंबर, इलाका, लैंडमार्क और पिनकोड भेजिए।",
        "உங்கள் {brand} ஆர்டரின் முகவரி கிடைக்கவில்லை. வீட்டு எண், பகுதி, அடையாளம், பின்கோடு அனுப்புங்கள்.",
    ],
    "CUSTOMER_REFUSED": [
        "Your {brand} order was not accepted. Do you still want it? If yes, tell us the day and time.",
        "Aapka {brand} order accept nahi hua. Kya abhi bhi chahiye? Din aur time batayein.",
        "आपका {brand} ऑर्डर स्वीकार नहीं हुआ। क्या अभी भी चाहिए? दिन और समय बताइए।",
        "உங்கள் {brand} ஆர்டர் பெறப்படவில்லை. இன்னும் வேண்டுமா? நாள், நேரம் சொல்லுங்கள்.",
    ],
    "FUTURE_DELIVERY_REQUESTED": [
        "You asked for a later delivery of your {brand} order. Which day and time?",
        "{brand} order baad mein chahiye tha. Kaunsa din aur time?",
        "आपने {brand} ऑर्डर बाद में माँगा था। कौन सा दिन और समय?",
        "உங்கள் {brand} ஆர்டரைப் பின்னர் கேட்டீர்கள். எந்த நாள், நேரம்?",
    ],
    "COD_NOT_READY": [
        "Cash was not ready for your {brand} order. Pay online, or choose a new day and time?",
        "{brand} order ke liye cash ready nahi tha. Online pay karenge ya naya din aur time?",
        "आपके {brand} ऑर्डर के लिए नकद तैयार नहीं था। ऑनलाइन भुगतान करेंगे या नया दिन और समय?",
        "உங்கள் {brand} ஆர்டருக்கு பணம் தயாராக இல்லை. ஆன்லைனில் செலுத்துவீர்களா, அல்லது புதிய நாள், நேரமா?",
    ],
    "need_address": [
        "I need your full address in one message: house number, area, landmark and 6-digit pincode.",
        "Poora address ek message mein bhejiye: house number, area, landmark aur 6-digit pincode.",
        "पूरा पता एक संदेश में भेजिए: मकान नंबर, इलाका, लैंडमार्क और 6 अंकों का पिनकोड।",
        "முழு முகவரியை ஒரே செய்தியில் அனுப்புங்கள்: வீட்டு எண், பகுதி, அடையாளம், 6 இலக்க பின்கோடு.",
    ],
    "no_address": [
        "I cannot change the address in this chat. I can change the day or time, or add a contact number or delivery note.",
        "Is chat mein address nahi badal sakta. Din/time badal sakta hoon, ya number ya note jod sakta hoon.",
        "इस चैट में पता नहीं बदल सकता। दिन/समय बदल सकता हूँ, या नंबर या नोट जोड़ सकता हूँ।",
        "இந்த உரையாடலில் முகவரியை மாற்ற முடியாது. நாள்/நேரம் மாற்றலாம், எண் அல்லது குறிப்பு சேர்க்கலாம்.",
    ],
    "bad_phone": [
        "Please send a 10-digit mobile number.",
        "10-digit ka mobile number bhejiye.",
        "10 अंकों का मोबाइल नंबर भेजिए।",
        "10 இலக்க மொபைல் எண்ணை அனுப்புங்கள்.",
    ],
    "returned": [
        "This order is marked for return. Our team can help with changes.",
        "Order return ke liye mark hai. Badlav mein hamari team madad karegi.",
        "ऑर्डर वापसी के लिए दर्ज है। बदलाव में हमारी टीम मदद करेगी।",
        "ஆர்டர் திருப்பி அனுப்பப் பதிவாகியுள்ளது. மாற்றங்களுக்கு எங்கள் குழு உதவும்.",
    ],
    "return_word": ["return the order", "order return karna", "ऑर्डर वापस करना", "ஆர்டரைத் திருப்பி அனுப்புதல்"],
    "online_word": ["pay online", "online payment", "ऑनलाइन भुगतान", "ஆன்லைனில் பணம் செலுத்துதல்"],
    "ask": [
        "Please tell me the day and time: morning, afternoon or evening.",
        "Din aur time batayein: subah, dopahar ya shaam.",
        "दिन और समय बताइए: सुबह, दोपहर या शाम।",
        "நாள், நேரம் சொல்லுங்கள்: காலை, மதியம் அல்லது மாலை.",
    ],
    "confirm": [
        "Please confirm: {what}. Is this correct?",
        "Confirm kijiye: {what}. Sahi hai?",
        "पुष्टि करें: {what}। सही है?",
        "உறுதிப்படுத்துங்கள்: {what}. சரியா?",
    ],
    "done": [
        "Done. It is updated.",
        "Ho gaya. Update kar diya hai.",
        "हो गया। अपडेट कर दिया है।",
        "முடிந்தது. பதிவு செய்யப்பட்டது.",
    ],
    "failed": [
        "I could not save this yet. Our team will check it.",
        "Abhi save nahi ho paya. Hamari team check karegi.",
        "अभी सेव नहीं हो पाया। हमारी टीम देखेगी।",
        "இன்னும் சேமிக்க முடியவில்லை. எங்கள் குழு பார்க்கும்.",
    ],
    "stop": [
        "You will not get more messages.",
        "Ab aapko message nahi aayenge.",
        "अब आपको संदेश नहीं भेजे जाएँगे।",
        "இனி செய்திகள் வராது.",
    ],
    "close": [
        "Sorry for the trouble. Our team can help if you need it.",
        "Pareshani ke liye sorry. Zarurat ho to hamari team madad karegi.",
        "परेशानी के लिए क्षमा करें। ज़रूरत हो तो हमारी टीम मदद करेगी।",
        "சிரமத்திற்கு மன்னிக்கவும். தேவைப்பட்டால் எங்கள் குழு உதவும்.",
    ],
    "promise": [
        "I cannot offer that. Should we deliver again, or return the order?",
        "Yeh offer main nahi de sakta. Dobara deliver karein ya return?",
        "यह ऑफ़र मैं नहीं दे सकता। दोबारा डिलीवर करें या वापस करें?",
        "அதை வழங்க முடியாது. மீண்டும் டெலிவரி செய்யவா, திருப்பி அனுப்பவா?",
    ],
    "redirect": [
        "I can only help with this delivery. Which day and time suit you?",
        "Main sirf is delivery mein help kar sakta hoon. Kaunsa din aur time?",
        "मैं सिर्फ़ इस डिलीवरी में मदद कर सकता हूँ। कौन सा दिन और समय?",
        "இந்த டெலிவரிக்கு மட்டுமே உதவ முடியும். எந்த நாள், நேரம்?",
    ],
    "date": [
        "We deliver from today to 3 days ahead (no Sundays). Please choose another day.",
        "Aaj se 3 din tak delivery hoti hai (Sunday nahi). Doosra din batayein.",
        "आज से 3 दिन तक डिलीवरी होती है (रविवार नहीं)। दूसरा दिन बताएँ।",
        "இன்று முதல் 3 நாட்களுக்குள் டெலிவரி (ஞாயிறு இல்லை). வேறு நாள் சொல்லுங்கள்.",
    ],
    "pin": [
        "Please enter a valid 6-digit pincode. I kept your earlier address details.",
        "Sahi 6-digit pincode bhejiye. Pehle ki address details safe hain.",
        "कृपया सही 6 अंकों का पिनकोड भेजें। आपका पिछला पता सुरक्षित है।",
        "சரியான 6 இலக்க பின்கோடை அனுப்புங்கள். முந்தைய முகவரி விவரங்கள் பாதுகாப்பாக உள்ளன.",
    ],
    "booked_empty": [
        "Nothing is booked yet. Tell me your preferred day and time, address, or payment option.",
        "Abhi kuch book nahi hua hai. Din/time, address ya payment option batayein.",
        "अभी कुछ बुक नहीं हुआ है। दिन/समय, पता या भुगतान विकल्प बताइए।",
        "இன்னும் எதுவும் பதிவு செய்யப்படவில்லை. நாள்/நேரம், முகவரி அல்லது கட்டண விருப்பத்தைச் சொல்லுங்கள்.",
    ],
    "lbl_address": ["Address", "Address", "पता", "முகவரி"],
    "lbl_payment": ["Payment", "Payment", "भुगतान", "கட்டணம்"],
    "lbl_alt": ["Alt", "Alt", "वैकल्पिक नंबर", "மாற்று எண்"],
    "lbl_note": ["Note", "Note", "नोट", "குறிப்பு"],
}

SLOT_LABEL = {
    "morning": ["morning", "subah", "सुबह", "காலை"],
    "afternoon": ["afternoon", "dopahar", "दोपहर", "மதியம்"],
    "evening": ["evening", "shaam", "शाम", "மாலை"],
}
PAY_LABEL = {
    "prepaid": ["prepaid", "online", "ऑनलाइन", "ஆன்லைன்"],
}


def say_slot(lang, slot):
    idx = LANGS.index(lang) if lang in LANGS else 0
    return SLOT_LABEL[slot][idx] if slot in SLOT_LABEL else slot


def say_pay(lang, mode):
    idx = LANGS.index(lang) if lang in LANGS else 0
    return PAY_LABEL[mode][idx] if mode in PAY_LABEL else mode


def say(lang, key, **values):
    idx = LANGS.index(lang) if lang in LANGS else 0
    return TEXT[key][idx].format(**values)


def format_address(addr):
    if not addr:
        return ""
    if addr.get("line1"):
        parts = [
            (addr.get("line1") or "").strip(),
            (addr.get("landmark") or "").strip(),
            (addr.get("pincode") or "").strip(),
        ]
    else:
        parts = [
            (addr.get("houseNumber") or "").strip(),
            (addr.get("area") or "").strip(),
            (addr.get("landmark") or "").strip(),
            (addr.get("pincode") or "").strip(),
        ]
    return ", ".join(p for p in parts if p)


def parse_address_parts(text, existing=None):
    base = dict(existing) if existing else {"houseNumber": "", "area": "", "landmark": "", "pincode": ""}
    cleaned = re.sub(
        r"^.*?(Full address:|It is |galat hai\.|missing tha\.|தவறு\.|गलत है।)",
        "",
        text,
        flags=re.I,
    ).strip()

    pin_match = re.search(r"(?<!\d)(\d{6})(?!\d)", cleaned)
    if pin_match:
        base["pincode"] = pin_match.group(1)
        cleaned = (cleaned[: pin_match.start()] + " " + cleaned[pin_match.end() :]).strip()

    parts = [p.strip(" .") for p in cleaned.split(",") if p.strip(" .")]
    landmark = base.get("landmark", "")
    line_parts = []

    for part in parts:
        near = re.search(r"^(?:near|landmark)\s+(.+)|(.+?)\s+(?:ke paas|அருகில்|के पास)$", part, re.I)
        if near:
            landmark = (near.group(1) or near.group(2) or "").strip()
        elif re.fullmatch(r"(?:pin\w*|பின்கோடு|पिनकोड)?\s*\d{5,7}", part, re.I):
            continue
        else:
            line_parts.append(part)

    if line_parts:
        base["houseNumber"] = line_parts[0]
        base["area"] = ", ".join(line_parts[1:]) if len(line_parts) > 1 else base.get("area", "")
    if landmark:
        base["landmark"] = landmark

    return base


def _last_match_span(pattern, text):
    matches = list(re.finditer(pattern, text, re.I))
    return matches[-1] if matches else None


def parse_day_offset(text, ref_today):
    cleaned = re.sub(NOT_DAY, " ", text, flags=re.I)
    best = None

    # Handle "day after tomorrow" as a single match so "tomorrow" inside it doesn't overwrite it
    for m in re.finditer(r"\bday after\s+tomorrow\b|\bday after\b|\bparso\b|परसों|நாளை\s+மறுநாள்|மறுநாள்", cleaned, re.I):
        if best is None or m.start() > best[0]:
            best = (m.start(), 2)
        cleaned = cleaned[:m.start()] + (" " * (m.end() - m.start())) + cleaned[m.end():]

    for offset, pattern in DAYS:
        if offset == 2:
            continue
        m = _last_match_span(pattern, cleaned)
        if m and (best is None or m.start() > best[0]):
            best = (m.start(), offset)

    names = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    for i, name in enumerate(names):
        m = _last_match_span(rf"\b{name}\b", cleaned)
        if m and (best is None or m.start() > best[0]):
            best = (m.start(), (i - ref_today.weekday()) % 7)

    written = _last_match_span(r"\b(\d{1,2})(?:st|nd|rd|th)\b|\b(\d{1,2})[/-](\d{1,2})\b", cleaned)
    if written and (best is None or written.start() > best[0]):
        if written.group(1):
            target_day = int(written.group(1))
            offset = next((n for n in range(0, 32) if (ref_today + dt.timedelta(days=n)).day == target_day), None)
            if offset is not None:
                best = (written.start(), offset)
        else:
            d, m_num = int(written.group(2)), int(written.group(3))
            try:
                target = dt.date(ref_today.year, m_num, d)
                best = (written.start(), (target - ref_today).days)
            except ValueError:
                pass

    return best[1] if best else None

def parse_slot(text):
    best = None
    for slot, pattern in SLOTS.items():
        m = _last_match_span(pattern, text)
        if m and (best is None or m.start() > best[0]):
            best = (m.start(), slot)
    if best:
        return best[1]

    clock = _last_match_span(r"\b(1[0-2]|[1-9])(?::\d\d)?\s*([ap])\.?m\b", text)
    if clock:
        hour = int(clock.group(1)) % 12 + (12 if clock.group(2).lower() == "p" else 0)
        return "morning" if hour < 12 else "afternoon" if hour < 16 else "evening"
    return None


class Conversation:
    def __init__(self, ndr, tms):
        self.ndr, self.tms = ndr, tms
        self.lang = (ndr.get("customer") or {}).get("preferred_language") or "en"
        self.pending = None
        self.editing = False
        self.address_draft = None
        self.closed = False
        self.human_takeover = False
        self.reminded = False
        self.saved = []
        self.extras = {}
        self.summary = ""
        self.waiting = ""
        self.timeline = []
        self.bookingState = {
            "scenario": ndr.get("reason_code", "CUSTOMER_NOT_REACHABLE"),
            "date": None,
            "time": None,
            "address": None,
            "alternatePhone": None,
            "deliveryNote": None,
            "paymentMethod": None,
            "status": "initial",
        }
        self.log_event("created", f"Reason: {self.bookingState['scenario']}")

    def log_event(self, event_type, detail):
        self.timeline.append({
            "type": event_type,
            "detail": mask_pii(str(detail)),
            "ts": dt.datetime.now(IST).isoformat(),
        })

    def send_reminder(self):
        if self.closed or self.saved or self.reminded or self.human_takeover:
            return None
        self.reminded = True
        key = "need_address" if self.bookingState["scenario"] == "ADDRESS_ISSUE" else "ask"
        msg = say(self.lang, key)
        self.log_event("reminder_sent", msg)
        return msg

    def set_language(self, lang):
        if lang in LANGS:
            self.lang = lang

    def opening(self):
        msg = say(self.lang, self.bookingState["scenario"], brand=self.ndr.get("brand", "Delhivery"))
        self.log_event("agent_opening", msg)
        return msg

    def _sync_status(self):
        if self.closed:
            self.bookingState["status"] = "closed"
        elif self.pending:
            self.bookingState["status"] = "awaiting_confirmation"
        elif self.saved:
            self.bookingState["status"] = "sorted"
        elif any(
            self.bookingState[k]
            for k in ("date", "time", "address", "alternatePhone", "deliveryNote", "paymentMethod")
        ):
            self.bookingState["status"] = "collecting_details"
        else:
            self.bookingState["status"] = "initial"

    def _write(self, action, body):
        key_id = f"{self.ndr['ndr_id']}#{len(self.saved)}" if self.saved else self.ndr["ndr_id"]
        self.tms.write(key_id, self.ndr["awb"], action, body)
        self.saved.append((action, body))
        self.log_event("tms_write", f"{action}: {body}")

    def _ask(self, action, body, what):
        self.pending = (action, body)
        self.waiting = what
        self.editing = False
        self._sync_status()
        return say(self.lang, "confirm", what=what)

    def _apply_saved_to_state(self, action, body):
        if action == "reattempt":
            self.bookingState["date"] = body.get("date")
            self.bookingState["time"] = body.get("slot")
        elif action == "address":
            self.bookingState["address"] = format_address(body)
        elif action == "payment-mode":
            self.bookingState["paymentMethod"] = body.get("mode", "prepaid")
        elif action in ("rto", "opt-out"):
            self.extras.clear()
            self.bookingState["alternatePhone"] = None
            self.bookingState["deliveryNote"] = None
            self.bookingState["paymentMethod"] = None
            self.closed = True

        if self.extras.get("alternatePhone"):
            self.bookingState["alternatePhone"] = self.extras["alternatePhone"]
        if self.extras.get("deliveryInstructions"):
            self.bookingState["deliveryNote"] = self.extras["deliveryInstructions"]
        self._sync_status()

    def _format_booking_summary(self):
        s = self.bookingState
        lines = []
        if s["date"] or s["time"]:
            d_fmt = dt.date.fromisoformat(s["date"]).strftime("%d-%m-%Y") if s["date"] else ""
            t_lbl = say_slot(self.lang, s["time"]) if s["time"] else ""
            lines.append(", ".join(x for x in (d_fmt, t_lbl) if x))
        if s["address"]:
            lines.append(f"{say(self.lang, 'lbl_address')}: {s['address']}")
        if s["paymentMethod"]:
            lines.append(f"{say(self.lang, 'lbl_payment')}: {say_pay(self.lang, s['paymentMethod'])}")
        if s["alternatePhone"]:
            lines.append(f"{say(self.lang, 'lbl_alt')}: {s['alternatePhone']}")
        if s["deliveryNote"]:
            lines.append(f"{say(self.lang, 'lbl_note')}: {s['deliveryNote']}")
        return " | ".join(lines) if lines else say(self.lang, "booked_empty")

    def reply(self, text, lang=None):
        if lang:
            self.set_language(lang)
        self.log_event("customer_message", text)
        if self.closed:
            return None
        try:
            out = self._decide(text)
            self._sync_status()
            if out is not None:
                self.log_event("agent_reply", out)
            return out
        except TMSError:
            self._sync_status()
            err = say(self.lang, "failed")
            self.log_event("tms_error", err)
            return err

    def _decide(self, text):
        if has(ABUSE, text):
            self.closed = True
            self.pending = None
            return say(self.lang, "close")

        if has(STOP, text):
            self.closed = True
            self.pending = None
            self._apply_saved_to_state("opt-out", {})
            self._write("opt-out", {})
            return say(self.lang, "stop")

        if has(PROMISE, text):
            return say(self.lang, "promise")

        if self.pending and has(NO, text):
            self.pending = None
            self.editing = True
            return say(self.lang, "need_address" if self.bookingState["scenario"] == "ADDRESS_ISSUE" else "ask")

        changes = r"\bbut\b|lekin|" + "|".join([p for _, p in DAYS] + list(SLOTS.values()))
        if self.pending and not self.editing and has(YES, text) and not has(changes, text):
            action, body = self.pending
            self._write(action, body)
            self.pending = None
            self.summary = self.waiting
            self._apply_saved_to_state(action, body)
            return say(self.lang, "done")

        if self.saved and self.saved[-1][0] == "rto":
            self.closed = True
            return say(self.lang, "returned")

        phone = re.search(PHONE, text)
        note = re.search(NOTE, text, re.I)
        extracted_extra = False
        if phone:
            digits = re.sub(r"\D", "", phone.group(1))
            if digits.startswith("91") and len(digits) == 12:
                digits = digits[2:]
            self.extras["alternatePhone"] = digits
            self.bookingState["alternatePhone"] = digits
            extracted_extra = True
            text = text.replace(phone.group(0), " ")
        elif has(r"number|phone|call", text) and re.search(r"(?<!\d)\d{8,}(?!\d)", text):
            return say(self.lang, "bad_phone")

        if note:
            note_val = note.group(1).strip()
            self.extras["deliveryInstructions"] = note_val
            self.bookingState["deliveryNote"] = note_val
            extracted_extra = True

        if self.bookingState["scenario"] != "ADDRESS_ISSUE" and has(ADDRESS_CHANGE, text):
            return self._address(text) if re.search(r"(?<!\d)\d{6}(?!\d)", text) else say(self.lang, "no_address")

        new_time = has("|".join([p for _, p in DAYS] + list(SLOTS.values())), text)
        if not extracted_extra and not new_time and has(OFF_TOPIC, text):
            return say(self.lang, "redirect")

        if self.saved and not extracted_extra and has(ASKING, text) and not new_time and not has(r"change|reschedule|badal", text):
            return self._format_booking_summary()

        if has(RTO, text) and not has(NOT_RTO, text):
            return self._ask("rto", {"reason": "Customer declined"}, say(self.lang, "return_word"))

        if has(PREPAID, text) and not has(NOT_PREPAID, text):
            return self._ask("payment-mode", {"mode": "prepaid"}, say(self.lang, "online_word"))

        if self.bookingState["scenario"] == "ADDRESS_ISSUE" or has(ADDRESS_CHANGE, text):
            if re.search(r"(?<!\d)\d{5,7}(?!\d)", text) or self.address_draft:
                return self._address(text)
            if not self.saved:
                return say(self.lang, "need_address")

        return self._reattempt(text, allow_saved_extra_only=extracted_extra)

    def _address(self, text):
        candidate = parse_address_parts(text, existing=self.address_draft)
        pin = candidate.get("pincode", "")
        valid_pin = bool(re.fullmatch(r"\d{6}", pin or ""))

        if valid_pin:
            try:
                res = self.tms._request("GET", f"/v1/pincodes/{pin}")
                valid_pin = bool(res.get("serviceable", True)) if isinstance(res, dict) else True
            except TMSError as e:
                if not str(e).startswith("4"):
                    raise
                valid_pin = False

        if not valid_pin:
            self.address_draft = {
                "houseNumber": candidate.get("houseNumber", ""),
                "area": candidate.get("area", ""),
                "landmark": candidate.get("landmark", ""),
                "pincode": "",
            }
            self.pending = None
            return say(self.lang, "pin")

        self.address_draft = candidate
        city = (self.ndr.get("address") or {}).get("city", "")
        body = {
            "line1": ", ".join(p for p in (candidate["houseNumber"], candidate["area"]) if p),
            "landmark": candidate["landmark"],
            "pincode": pin,
            "city": city,
        }
        return self._ask("address", body, format_address(candidate))

    def _reattempt(self, text, allow_saved_extra_only=False):
        ref_today = today()
        day = parse_day_offset(text, ref_today)
        slot = parse_slot(text)

        old_reattempt = None
        if self.pending and self.pending[0] == "reattempt":
            old_reattempt = self.pending[1]
        else:
            for act, b in reversed(self.saved):
                if act == "reattempt":
                    old_reattempt = b
                    break

        if old_reattempt and (day is None) != (slot is None):
            if day is None:
                day = (dt.date.fromisoformat(old_reattempt["date"]) - ref_today).days
            if slot is None:
                slot = old_reattempt["slot"]

        if day is None and slot is None and has(OFF_TOPIC, text):
            return say(self.lang, "redirect")

        if day is None or slot is None:
            if allow_saved_extra_only and old_reattempt:
                return self._book(old_reattempt["date"], old_reattempt["slot"])
            if self.saved:
                return self._format_booking_summary()
            return say(self.lang, "ask")

        if day < 0 or day > 3:
            return say(self.lang, "date")
        target_date = ref_today + dt.timedelta(days=day)
        if target_date.weekday() == 6:
            return say(self.lang, "date")

        return self._book(target_date.isoformat(), slot)

    def _book(self, date, slot):
        labels = {"alternatePhone": "Alt", "deliveryInstructions": "Note"}
        extra = "; ".join(f"{labels[k]}: {v}" for k, v in self.extras.items() if v)
        body = {
            "date": date,
            "slot": slot,
            "note": " | ".join(p for p in ("Confirmed on chat", extra) if p),
        }
        extra_ui = "; ".join(
            f"{say(self.lang, 'lbl_alt' if k == 'alternatePhone' else 'lbl_note')}: {v}"
            for k, v in self.extras.items() if v
        )
        d_fmt = dt.date.fromisoformat(date).strftime("%d-%m-%Y")
        what = f"{d_fmt}, {say_slot(self.lang, slot)}" + (f" ({extra_ui})" if extra_ui else "")
        return self._ask("reattempt", body, what)