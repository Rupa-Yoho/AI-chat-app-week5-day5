"""Part 2: CORS, session list, stream failures and the stop button."""
import asyncio
from types import SimpleNamespace as NS

from app import llm
from tests.conftest import A, B, chunk


def new_session(client):
    return client.post("/sessions", headers=A).json()["id"]


def test_cors_allows_only_the_frontend(client):
    ask = {"Access-Control-Request-Method": "POST",
           "Access-Control-Request-Headers": "x-api-key,content-type"}
    ok = client.options("/sessions", headers={**ask, "Origin": "http://localhost:5500"})
    assert ok.headers["access-control-allow-origin"] == "http://localhost:5500"
    bad = client.options("/sessions", headers={**ask, "Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in bad.headers


def test_session_list_is_per_key(client):
    first, second = new_session(client), new_session(client)
    assert [s["id"] for s in client.get("/sessions", headers=A).json()] == [second, first]
    assert client.get("/sessions", headers=B).json() == []


def test_broken_stream_keeps_partial_answer(client, monkeypatch):
    async def open_stream(_):
        async def gen():
            yield chunk("partial")
            raise RuntimeError("connection lost")
        return gen()

    monkeypatch.setattr(llm, "open_stream", open_stream)
    sid = new_session(client)
    r = client.post(f"/sessions/{sid}/chat", json={"message": "hi"}, headers=A)
    assert r.text.startswith("partial") and llm.FRIENDLY_ERROR in r.text
    rows = client.get(f"/sessions/{sid}/messages", headers=A).json()
    assert rows[-1]["content"] == "partial"


def test_open_stream_calls_provider(monkeypatch):
    async def create(**kwargs):
        return kwargs

    fake = NS(chat=NS(completions=NS(create=create)))
    monkeypatch.setattr(llm, "get_client", lambda: fake)
    sent = asyncio.run(llm.open_stream([{"role": "user", "content": "hi"}]))
    assert sent["stream"] is True


def test_client_settings():
    client = llm.get_client()
    assert client.max_retries == 0


def test_blank_message_is_rejected(client):
    sid = new_session(client)
    r = client.post(f"/sessions/{sid}/chat", json={"message": " "}, headers=A)
    assert r.status_code == 422