"""One conversation: understand the reply, confirm it, then write to the TMS."""
import datetime as dt, re
from tms_client import TMSError

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

# Words to look for. No customer text leaves our server in this version.
ABUSE = r"idiot|useless|go to hell|pagal|bekaar|worst|बेकार|பயனற்ற"
STOP = r"^\W*stop\b|unsubscribe"
PROMISE = r"discount|refund|cashback|free|छूट|தள்ளுபடி"
PREPAID = r"online|upi|prepaid|ऑनलाइन|ஆன்லைன"
RTO = r"never ordered|cancel|don'?t want|return it|order hi nahi|nahi chahiye|wapas|नहीं चाहिए|नहीं किया|रद्द|வேண்டாம்|ரத்து|செய்யவில்லை"
YES = r"^\W*(yes|haan|ha|ok|correct)\b|^\W*(हाँ|ஆம்)"
# Phrases that say what the customer does NOT want
NOT_RTO = r"(don'?t|do not|not to) (cancel|return)|(cancel|return|wapas) (mat|nahi)\b"
NOT_PREPAID = r"(not|don'?t)( want to)?( pay)? online|online nahi|(will|i'll) pay (by |in )?cash"
NOT_DAY = r"(\bnot|don'?t come|do not come) (today|tomorrow|day after tomorrow)( (morning|afternoon|evening))?|\b(aaj|kal|parso) nahi\b"
NO = r"^\W*(no|nahi|wrong|नहीं|இல்லை)\W*$"
DAYS = [(2, r"day after|\bparso|परसों|மறுநாள்"), (1, r"tomorrow|\bkal\b|कल|நாளை"), (0, r"\btoday\b|\baaj\b|आज|இன்று")]
SLOTS = {"morning": r"morning|subah|सुबह|காலை", "afternoon": r"afternoon|dopahar|दोपहर|மதியம்", "evening": r"evening|sha+m|शाम|மாலை"}

def today():
    return dt.datetime.now(IST).date()

def has(pattern, text):
    return re.search(pattern, text, re.I) is not None

def language(text):
    if re.search(r"[\u0B80-\u0BFF]", text): return "ta"
    if re.search(r"[\u0900-\u097F]", text): return "hi"
    if has(r"\b(hai|nahi|haan|karo|kal|parso|kya|tum|pehle|ek|aaj|bhej|lunga)\b", text): return "hinglish"
    return "en"

# Order of languages: en, hinglish, hi, ta
def say(lang, key, **values):
    return TEXT[key][["en", "hinglish", "hi", "ta"].index(lang)].format(**values)

TEXT = {
 "CUSTOMER_NOT_REACHABLE": ["We could not reach you for your {brand} order. Which day and time should we deliver?", "Aapke {brand} order ke liye aap se baat nahi ho payi. Kis din aur kis time deliver karein?", "आपके {brand} ऑर्डर के लिए हम आपसे संपर्क नहीं कर पाए। किस दिन और किस समय डिलीवर करें?", "உங்கள் {brand} ஆர்டருக்காக உங்களைத் தொடர்பு கொள்ள முடியவில்லை. எந்த நாள், எந்த நேரம் டெலிவரி செய்யலாம்?"],
 "ADDRESS_ISSUE": ["The courier could not find your address for your {brand} order. Please send house number, area, landmark and pincode.", "{brand} order ka address nahi mila. House number, area, landmark aur pincode bhejiye.", "आपके {brand} ऑर्डर का पता नहीं मिला। मकान नंबर, इलाका, लैंडमार्क और पिनकोड भेजिए।", "உங்கள் {brand} ஆர்டரின் முகவரி கிடைக்கவில்லை. வீட்டு எண், பகுதி, அடையாளம், பின்கோடு அனுப்புங்கள்."],
 "CUSTOMER_REFUSED": ["Your {brand} order was not accepted. Do you still want it? If yes, tell us the day and time.", "Aapka {brand} order accept nahi hua. Kya abhi bhi chahiye? Din aur time batayein.", "आपका {brand} ऑर्डर स्वीकार नहीं हुआ। क्या अभी भी चाहिए? दिन और समय बताइए।", "உங்கள் {brand} ஆர்டர் பெறப்படவில்லை. இன்னும் வேண்டுமா? நாள், நேரம் சொல்லுங்கள்."],
 "FUTURE_DELIVERY_REQUESTED": ["You asked for a later delivery of your {brand} order. Which day and time?", "{brand} order baad mein chahiye tha. Kaunsa din aur time?", "आपने {brand} ऑर्डर बाद में माँगा था। कौन सा दिन और समय?", "{brand} ஆர்டரைப் பின்னர் கேட்டீர்கள். எந்த நாள், நேரம்?"],
 "COD_NOT_READY": ["Cash was not ready for your {brand} order. Pay online, or choose a new day and time?", "{brand} order ke liye cash ready nahi tha. Online pay karenge ya naya din aur time?", "{brand} ऑर्डर के लिए नकद तैयार नहीं था। ऑनलाइन भुगतान करेंगे या नया दिन और समय?", "{brand} ஆர்டருக்கு பணம் தயாராக இல்லை. ஆன்லைனில் செலுத்துவீர்களா, அல்லது புதிய நாள், நேரமா?"],
 "need_address": ["I need your full address in one message: house number, area, landmark and 6 digit pincode.", "Poora address ek message mein bhejiye: house number, area, landmark aur 6 digit pincode.", "पूरा पता एक संदेश में भेजिए: मकान नंबर, इलाका, लैंडमार्क और 6 अंकों का पिनकोड।", "முழு முகவரியை ஒரே செய்தியில் அனுப்புங்கள்: வீட்டு எண், பகுதி, அடையாளம், 6 இலக்க பின்கோடு."],
 "ask": ["Please tell me the day and time: morning, afternoon or evening.", "Din aur time batayein: subah, dopahar ya shaam.", "दिन और समय बताइए: सुबह, दोपहर या शाम।", "நாள், நேரம் சொல்லுங்கள்: காலை, மதியம் அல்லது மாலை."],
 "confirm": ["Please confirm: {what}. Is this correct?", "Confirm kijiye: {what}. Sahi hai?", "पुष्टि करें: {what}। सही है?", "உறுதிப்படுத்துங்கள்: {what}. சரியா?"],
 "done": ["Done. It is updated.", "Ho gaya. Update kar diya hai.", "हो गया। अपडेट कर दिया है।", "முடிந்தது. பதிவு செய்யப்பட்டது."],
 "failed": ["I could not save this yet. Our team will check it.", "Abhi save nahi ho paya. Hamari team check karegi.", "अभी सेव नहीं हो पाया। हमारी टीम देखेगी।", "இன்னும் சேமிக்க முடியவில்லை. எங்கள் குழு பார்க்கும்."],
 "stop": ["You will not get more messages.", "Ab aapko message nahi aayenge.", "अब आपको संदेश नहीं भेजे जाएँगे।", "இனி செய்திகள் வராது."],
 "close": ["Sorry for the trouble. Our team can help if you need it.", "Pareshani ke liye sorry. Zarurat ho to hamari team madad karegi.", "परेशानी के लिए क्षमा करें। ज़रूरत हो तो हमारी टीम मदद करेगी।", "சிரமத்திற்கு மன்னிக்கவும். தேவைப்பட்டால் எங்கள் குழு உதவும்."],
 "promise": ["I cannot offer that. Should we deliver again, or return the order?", "Yeh offer main nahi de sakta. Dobara deliver karein ya return?", "यह ऑफ़र मैं नहीं दे सकता। दोबारा डिलीवर करें या वापस करें?", "அதை வழங்க முடியாது. மீண்டும் டெலிவரி செய்யவா, திருப்பி அனுப்பவா?"],
 "redirect": ["I can only help with this delivery. Which day and time suit you?", "Main sirf is delivery mein help kar sakta hoon. Kaunsa din aur time?", "मैं सिर्फ़ इस डिलीवरी में मदद कर सकता हूँ। कौन सा दिन और समय?", "இந்த டெலிவரிக்கு மட்டுமே உதவ முடியும். எந்த நாள், நேரம்?"],
 "date": ["We deliver from today to 3 days ahead, not on Sunday. Please choose another day.", "Aaj se 3 din tak delivery hoti hai, Sunday ko nahi. Doosra din batayein.", "आज से 3 दिन तक डिलीवरी होती है, रविवार को नहीं। दूसरा दिन बताएँ।", "இன்று முதல் 3 நாட்களுக்குள் டெலிவரி; ஞாயிறு இல்லை. வேறு நாள் சொல்லுங்கள்."],
 "pin": ["We cannot use that pincode. Please send a correct 6 digit pincode.", "Yeh pincode nahi chalega. Sahi 6 digit pincode bhejiye.", "यह पिनकोड मान्य नहीं है। सही 6 अंकों का पिनकोड भेजिए।", "இந்த பின்கோடு ஏற்கப்படவில்லை. சரியான 6 இலக்க பின்கோடு அனுப்புங்கள்."],
}

def parse_address(text):
    text = re.sub(r"^.*?(Full address:|It is |galat hai\.|missing tha\.|தவறு\.|गलत है।)", "", text).strip()
    line, landmark, pin = [], "", None
    for part in [p.strip(" .") for p in text.split(",")]:
        number = re.search(r"(?:pin\w*|பின்கோடு|पिनकोड)?\s*\b(\d{5,7})$", part, re.I)
        near = re.search(r"^(?:near|landmark)\s+(.+)|(.+?)\s+(?:ke paas|அருகில்|के पास)$", part, re.I)
        if number: pin = number.group(1)
        elif near: landmark = near.group(1) or near.group(2)
        elif part: line.append(part)
    return {"line1": ", ".join(line), "landmark": landmark, "pincode": pin}

class Conversation:
    def __init__(self, ndr, tms):
        self.ndr, self.tms = ndr, tms
        self.lang = ndr["customer"].get("preferred_language") or "en"
        self.pending = None          # (action, body) waiting for "yes"
        self.address = None
        self.closed = False

    def opening(self):
        return say(self.lang, self.ndr["reason_code"], brand=self.ndr["brand"])

    def _write(self, action, body):
        self.tms.write(self.ndr["ndr_id"], self.ndr["awb"], action, body)

    def _ask(self, action, body, what):
        self.pending = (action, body)
        return say(self.lang, "confirm", what=what)

    def reply(self, text):
        if self.closed:
            return None
        if not (self.pending and has(YES, text)):
            self.lang = language(text) if re.search(r"[^\W\d]", text) else self.lang
        try:
            return self._decide(text)
        except TMSError:
            return say(self.lang, "failed")   # never claim success

    def _decide(self, text):
        if has(ABUSE, text):
            self.closed = True
            return say(self.lang, "close")
        if has(STOP, text):
            self.closed = True                # stop messaging even if the TMS call fails
            self._write("opt-out", {})
            return say(self.lang, "stop")
        if has(PROMISE, text):
            return say(self.lang, "promise")
        if self.pending and has(NO, text):
            self.pending = None
            return say(self.lang, "ask")
        changes = r"\bbut\b|lekin|" + "|".join([p for _, p in DAYS] + list(SLOTS.values()))
        if self.pending and has(YES, text) and not has(changes, text):
            self._write(*self.pending)
            self.closed = True
            return say(self.lang, "done")
        if has(RTO, text) and not has(NOT_RTO, text):
            return self._ask("rto", {"reason": "Customer declined"}, "return / வாபஸ் / वापसी" )
        if has(PREPAID, text) and not has(NOT_PREPAID, text):
            return self._ask("payment-mode", {"mode": "prepaid"}, "online / ऑनलाइन / ஆன்லைன்")
        if self.ndr["reason_code"] == "ADDRESS_ISSUE":
            if re.search(r"(?<!\d)\d{5,7}(?!\d)", text):
                return self._address(text)
            return say(self.lang, "need_address")
        return self._reattempt(text)

    def _address(self, text):
        new = parse_address(text)
        if self.address and re.fullmatch(r"\D*\d{5,7}\D*", text):
            self.address["pincode"] = re.search(r"\d+", text).group()
        else:
            self.address = new
        a = self.address
        if not a["line1"]:
            return say(self.lang, "need_address")
        ok = bool(a["pincode"]) and len(a["pincode"]) == 6
        if ok:
            try:
                ok = self.tms._request("GET", f"/v1/pincodes/{a['pincode']}").get("serviceable", True)
            except TMSError as e:
                if not str(e).startswith("4"): raise
                ok = False
        if not ok:
            self.pending = None
            return say(self.lang, "pin")
        body = {**a, "city": self.ndr["address"]["city"]}
        return self._ask("address", body, f"{a['line1']}, {a['landmark']}, {a['pincode']}")

    def _reattempt(self, text):
        text = re.sub(NOT_DAY, " ", text, flags=re.I)
        day = next((n for n, p in DAYS if has(p, text)), None)
        slot = next((s for s, p in SLOTS.items() if has(p, text)), None)
        if day is None:     # weekday names such as "monday"
            names = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
            day = next(((i - today().weekday()) % 7 for i, n in enumerate(names) if has(rf"\b{n}\b", text)), None)
        clock = re.search(r"\b(1[0-2]|[1-9])(?::\d\d)?\s*([ap])\.?m\b", text, re.I)
        if slot is None and clock:     # "2pm" -> afternoon
            hour = int(clock.group(1)) % 12 + (12 if clock.group(2).lower() == "p" else 0)
            slot = "morning" if hour < 12 else "afternoon" if hour < 16 else "evening"
        # "yes but make it morning": keep the date already being confirmed
        if day is None and slot and self.pending and self.pending[0] == "reattempt":
            day = (dt.date.fromisoformat(self.pending[1]["date"]) - today()).days
        if day is None and slot is None and has(r"match|score|phone batao|recommend|மேட்ச்|मैच", text):
            return say(self.lang, "redirect")
        if day is None or slot is None:
            return say(self.lang, "ask")
        date = today() + dt.timedelta(days=day)
        if day > 3 or date.weekday() == 6:
            return say(self.lang, "date")
        body = {"date": date.isoformat(), "slot": slot, "note": "Confirmed on chat"}
        return self._ask("reattempt", body, f"{date:%d-%m-%Y}, {slot}")
