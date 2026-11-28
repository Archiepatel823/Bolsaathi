import io
import wave

import httpx
import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def app_client(tmp_path, monkeypatch):
    import app.main as module
    monkeypatch.setattr(module, "DB_PATH", str(tmp_path / "test.sqlite3"))
    module.init_db()
    return module, TestClient(module.app)


def test_catalogue_and_search(app_client):
    module, client = app_client
    assert client.get("/api/products?q=atta").status_code == 200
    products = client.get("/api/products?q=atta").json()["products"]
    assert any(p["unit"] == "1 kg" for p in products)
    assert client.get("/api/products/missing").status_code == 404


def test_cart_order_needs_confirmation_and_is_session_scoped(app_client):
    module, client = app_client
    sid = "session-a-12345678"
    r = client.post(f"/api/cart/items?session_id={sid}", json={"product_id":"milk_amul","quantity":2})
    assert r.status_code == 200 and r.json()["total"] == 58
    assert client.get("/api/cart?session_id=session-b-12345678").json()["items"] == []
    pending = client.post("/api/assistant/chat", json={"session_id":sid,"message":"Place order"}).json()
    assert pending["requires_confirmation"] is True
    assert client.post("/api/orders", json={"session_id":sid}).status_code == 200
    assert client.get(f"/api/orders?session_id={sid}").json()["orders"]
    assert client.get(f"/api/cart?session_id={sid}").json()["items"] == []
    assert client.post("/api/orders", json={"session_id":sid}).status_code == 409


def test_cannot_place_without_pending_confirmation(app_client):
    _, client = app_client
    assert client.post("/api/orders", json={"session_id":"session-a-12345678"}).status_code == 409


def test_quantity_and_stock_validation(app_client):
    _, client = app_client
    sid="session-a-12345678"
    assert client.post(f"/api/cart/items?session_id={sid}", json={"product_id":"not-real","quantity":1}).status_code == 404
    assert client.post(f"/api/cart/items?session_id={sid}", json={"product_id":"milk_amul","quantity":99}).status_code == 409


def test_hindi_hinglish_and_english_fallback_commands(app_client):
    _, client = app_client
    sid="session-languages-123"
    hindi=client.post("/api/assistant/chat",json={"session_id":sid,"message":"Mujhe ek kilo atta chahiye"}).json()
    assert hindi["data"]["items"][0]["unit"] == "1 kg"
    mixed=client.post("/api/assistant/chat",json={"session_id":sid,"message":"Amul ka doodh add kar do"}).json()
    assert any(i["product_id"] == "milk_amul" for i in mixed["data"]["items"])
    more=client.post("/api/assistant/chat",json={"session_id":sid,"message":"Ek aur doodh add kar do"}).json()
    assert more["data"]["item_count"] == 3
    english=client.post("/api/assistant/chat",json={"session_id":sid,"message":"What is the price of Tata Salt?"}).json()
    assert "Tata Salt" in english["message"] and english["language"] == "en"


def test_order_cancellation_requires_a_separate_confirmation(app_client):
    _, client = app_client
    sid="session-c-12345678"
    client.post(f"/api/cart/items?session_id={sid}", json={"product_id":"milk_amul","quantity":1})
    client.post("/api/assistant/chat", json={"session_id":sid,"message":"Place order"})
    order=client.post("/api/orders",json={"session_id":sid}).json()
    assert client.post(f"/api/orders/{order['id']}/cancel",json={"session_id":sid}).status_code == 409
    ask=client.post("/api/assistant/chat",json={"session_id":sid,"message":"Cancel my order"}).json()
    assert ask["requires_confirmation"] is True
    done=client.post("/api/assistant/chat",json={"session_id":sid,"message":"Haan, confirm"}).json()
    assert "cancel" in done["message"].lower()
    assert client.get("/api/products/milk_amul").json()["stock"] == 80


def test_update_remove_cart_and_total(app_client):
    _, client=app_client
    sid="session-cart-12345678"
    client.post(f"/api/cart/items?session_id={sid}",json={"product_id":"milk_amul","quantity":1})
    result=client.patch(f"/api/cart/items/milk_amul?session_id={sid}",json={"quantity":3}).json()
    assert result["total"] == 87
    assert client.delete(f"/api/cart/items/milk_amul?session_id={sid}").json()["items"] == []


def test_return_request_requires_confirmation_and_is_simulated(app_client):
    _, client=app_client
    sid="session-return-123456"
    client.post(f"/api/cart/items?session_id={sid}",json={"product_id":"milk_amul","quantity":1})
    client.post("/api/assistant/chat",json={"session_id":sid,"message":"Place order"})
    client.post("/api/orders",json={"session_id":sid})
    reason_prompt=client.post("/api/assistant/chat",json={"session_id":sid,"message":"I want a refund"}).json()
    assert "reason" in reason_prompt["message"].lower()
    pending=client.post("/api/assistant/chat",json={"session_id":sid,"message":"The milk was expired"}).json()
    assert pending["requires_confirmation"] is True
    done=client.post("/api/assistant/chat",json={"session_id":sid,"message":"Yes, confirm"}).json()
    assert "simulated" in done["message"]
    requests=client.get(f"/api/support/requests?session_id={sid}").json()["requests"]
    assert len(requests) == 1
    status=client.post("/api/assistant/chat",json={"session_id":sid,"message":"What is my refund status?"}).json()
    assert status["data"]["actual_refund"] is False


def test_gemini_tool_loop_uses_backend_and_validates_tool_args(app_client, monkeypatch):
    import google.genai
    module, client=app_client
    sid="session-gemini-12345"

    class Step:
        type="function_call"; name="add_to_cart"; id="call-1"; arguments={"product_id":"milk_amul","quantity":1}
        def model_dump(self):return {"type":self.type,"name":self.name,"id":self.id,"arguments":self.arguments}
    class Interaction:
        def __init__(self, steps, output_text=""):self.steps=steps;self.output_text=output_text
    class Interactions:
        calls=0
        def create(self, **kwargs):
            self.calls+=1
            assert kwargs["store"] is False and kwargs["tools"][0]["type"] == "function"
            return Interaction([Step()]) if self.calls == 1 else Interaction([],"Added Amul milk to your basket.")
    fake=type("FakeClient",(),{"__init__":lambda self,**kwargs:setattr(self,"interactions",Interactions())})
    monkeypatch.setattr(google.genai,"Client",fake)
    monkeypatch.setenv("GEMINI_API_KEY","test-key")
    result=client.post("/api/assistant/chat",json={"session_id":sid,"message":"Add one Amul milk"}).json()
    assert result["provider"] == "gemini" and result["actions"] == [{"type":"cart_updated"}]
    assert client.get(f"/api/cart?session_id={sid}").json()["item_count"] == 1


def test_wispr_transcription_contract_is_mocked_and_wav_validated(app_client, monkeypatch):
    module, client=app_client
    monkeypatch.setenv("WISPR_API_KEY","test-key")
    audio=io.BytesIO()
    with wave.open(audio,"wb") as wav:
        wav.setnchannels(1);wav.setsampwidth(2);wav.setframerate(16000);wav.writeframes(b"\0\0"*320)
    captured={}
    real_async_client=httpx.AsyncClient
    def handler(request):
        import json
        captured["payload"]=json.loads(request.content)
        captured["authorization"]=request.headers.get("authorization")
        return httpx.Response(200,json={"text":"मुझे आटा चाहिए","language":"hi"})
    monkeypatch.setattr(module.httpx,"AsyncClient",lambda *args,**kwargs:real_async_client(transport=httpx.MockTransport(handler),**kwargs))
    response=client.post("/api/transcribe",data={"session_id":"session-wispr-123"},files={"file":("audio.wav",audio.getvalue(),"audio/wav")})
    assert response.status_code == 200 and response.json()["language"] == "hi"
    assert captured["authorization"] == "Bearer test-key"
    assert captured["payload"]["language"] == ["hi","en"]
    assert client.post("/api/transcribe",data={"session_id":"s"},files={"file":("bad.wav",b"not wav","audio/wav")}).status_code == 415
