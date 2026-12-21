from unittest.mock import MagicMock
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import research_candles as api

TOKEN = "a" * 40

def client():
    app = FastAPI()
    app.include_router(api.router)
    return TestClient(app)

def test_disabled(monkeypatch):
    monkeypatch.delenv("MDE_RESEARCH_TOKEN", raising=False)
    assert client().get("/research/crypto/daily").status_code == 404

def test_unauthorized(monkeypatch):
    monkeypatch.setenv("MDE_RESEARCH_TOKEN", TOKEN)
    engine = MagicMock()
    monkeypatch.setattr(api, "get_engine", engine)
    assert client().get("/research/crypto/daily").status_code == 401
    assert client().get("/research/crypto/daily", headers={"X-Research-Token":"wrong"}).status_code == 401
    engine.assert_not_called()

def test_authorized(monkeypatch):
    monkeypatch.setenv("MDE_RESEARCH_TOKEN", TOKEN)
    engine = MagicMock()
    conn = engine.connect.return_value.__enter__.return_value
    conn.execute.return_value.mappings.return_value = [{"symbol":"BTC","close":100}]
    monkeypatch.setattr(api, "get_engine", lambda: engine)
    result = client().get("/research/crypto/daily", headers={"X-Research-Token":TOKEN})
    assert result.status_code == 200
    assert result.json()["ready"] is False
    assert result.json()["platform_verified"] is False
    assert result.headers["cache-control"] == "no-store"
    statements = [str(c.args[0]) for c in conn.execute.call_args_list]
    assert statements[0] == "SET TRANSACTION READ ONLY"
    assert "is_complete IS TRUE" in statements[-1]
    assert "LIMIT 1126" in statements[-1]

def test_database_failure(monkeypatch):
    monkeypatch.setenv("MDE_RESEARCH_TOKEN", TOKEN)
    def fail():
        raise RuntimeError("private database detail")
    monkeypatch.setattr(api, "get_engine", fail)
    result = client().get("/research/crypto/daily", headers={"X-Research-Token":TOKEN})
    assert result.status_code == 503
    assert "private database detail" not in result.text

def test_universe_limit(monkeypatch):
    monkeypatch.setenv("MDE_RESEARCH_TOKEN", TOKEN)
    engine = MagicMock()
    conn = engine.connect.return_value.__enter__.return_value
    conn.execute.return_value.mappings.return_value = [{"symbol":str(i)} for i in range(16)]
    monkeypatch.setattr(api, "get_engine", lambda: engine)
    assert client().get("/research/crypto/daily", headers={"X-Research-Token":TOKEN}).status_code == 503
