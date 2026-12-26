import httpx
from tms_client import TMSClient

def test_lost_response_is_retried_with_same_key():
    keys = []
    def fake_tms(request):
        keys.append(request.headers["Idempotency-Key"])
        if len(keys) == 1:
            raise httpx.ReadTimeout("response lost", request=request)
        return httpx.Response(200, json={"ok": True})
    client = TMSClient("test", transport=httpx.MockTransport(fake_tms), sleep=lambda s: None)
    assert client.write("NDR1", "AWB1", "rto", {"reason": "refused"}) == {"ok": True}
    assert len(keys) == 2 and keys[0] == keys[1]
