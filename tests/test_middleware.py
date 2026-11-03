import time
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from app.middleware import SecurityHeadersMiddleware, RateLimitMiddleware, get_client_ip

def test_security_headers():
    app = FastAPI()
    app.add_middleware(SecurityHeadersMiddleware)
    
    @app.get("/ping")
    def ping():
        return {"msg": "pong"}

    client = TestClient(app)
    res = client.get("/ping")
    assert res.headers["x-frame-options"] == "DENY"
    assert res.headers["x-content-type-options"] == "nosniff"
    assert "default-src 'self'" in res.headers["content-security-policy"]

def test_rate_limit_blocking(monkeypatch):
    app = FastAPI()
    app.add_middleware(RateLimitMiddleware)

    @app.post("/query")
    def fake_query():
        return {"status": "ok"}

    client = TestClient(app)
    # 模拟超过 20 次请求
    for i in range(20):
        res = client.post("/query")
        assert res.status_code == 200

    # 第 21 次应触发 429
    res_blocked = client.post("/query")
    assert res_blocked.status_code == 429
    assert "过于频繁" in res_blocked.json()["detail"] or "异常频繁" in res_blocked.json()["detail"]
