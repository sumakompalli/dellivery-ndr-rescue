"""Talks to the Dellivery TMS: rate limit, retries, pagination, safe writes."""
import collections, hashlib, json, threading, time
import httpx

BASE_URL = "https://d2fx6o52qv8n2b.cloudfront.net"

class TMSError(Exception):
    pass

class TMSClient:
    def __init__(self, api_key, transport=None, sleep=time.sleep, max_tries=5):
        self.http = httpx.Client(base_url=BASE_URL, timeout=15, transport=transport,
                                 headers={"Authorization": f"Bearer {api_key}"})
        self.sleep, self.max_tries = sleep, max_tries
        self.calls = collections.deque()   # times of recent requests
        self.lock = threading.Lock()

    def _wait_for_slot(self):
        """Stay under 30 requests in any 60 seconds (we use 28 for safety)."""
        with self.lock:
            now = time.monotonic()
            while self.calls and now - self.calls[0] > 60:
                self.calls.popleft()
            if len(self.calls) >= 28:
                self.sleep(60 - (now - self.calls[0]))
                self.calls.popleft()
            self.calls.append(time.monotonic())

    def _request(self, method, path, **kwargs):
        for attempt in range(self.max_tries):
            self._wait_for_slot()
            wait = 2 ** attempt            # 1, 2, 4, 8 seconds
            try:
                r = self.http.request(method, path, **kwargs)
            except httpx.TransportError as e:
                error = str(e)             # response lost or network down
            else:
                if r.status_code == 429:
                    wait = int(r.headers.get("Retry-After", wait))
                elif r.status_code < 500:
                    if r.is_error:         # our mistake: retrying will not help
                        raise TMSError(f"{r.status_code}: {r.text[:200]}")
                    return r.json()
                error = f"HTTP {r.status_code}"
            if attempt < self.max_tries - 1:
                self.sleep(wait)
        raise TMSError(f"{method} {path} failed: {error}")

    def list_ndrs(self, status="open"):
        page = 1
        while page:
            data = self._request("GET", "/v1/ndr",
                                 params={"status": status, "page": page, "per_page": 50})
            # Field name of the list is not documented: check it on the real sandbox
            yield from data.get("data") or data.get("items") or data.get("events") or []
            page = data.get("next_page")

    def write(self, ndr_id, awb, action, body):
        """action: reattempt | address | payment-mode | rto | opt-out.
        Same decision -> same key, so the TMS ignores repeats."""
        raw = json.dumps([ndr_id, awb, action, body], sort_keys=True)
        key = hashlib.sha256(raw.encode()).hexdigest()
        return self._request("POST", f"/v1/shipments/{awb}/{action}",
                             json=body, headers={"Idempotency-Key": key})
