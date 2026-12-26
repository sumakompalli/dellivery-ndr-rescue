# Dellivery NDR Rescue — Discovery Note
- Users & Process: D2C brands (~18% first-attempt COD failure; ₹150–₹200 RTO loss) and ops agents currently calling manually.
- Metrics: RTO reduction, re-attempt success rate, rescued %, time to resolve, human takeover rate, ₹ cost per rescued shipment.
- Scope: TMS client (rate limit, retry/backoff, pagination, idempotency), multilingual WhatsApp-style chat (en, hinglish, hi, ta), confirmation flow, timeline, ops console, PII masking, STOP opt-out.
- Non-Scope: Live Meta WhatsApp billing, live payment checkout links, automated outbound voice calls.
- Risks: Lost TMS responses (idempotency keys), abusive/dispute replies (polite close/RTO), wrong reschedules (explicit confirmation + timeline).