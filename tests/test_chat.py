import uuid
from concurrent.futures import ThreadPoolExecutor

import httpx
import openai
from tenacity import wait_none

from app import llm
from app.memory import sliding_window
from tests.conftest import A, B


def new_session(client, headers=A):
    return client.post("/sessions", headers=headers).json()["id"]


def say(client, sid, text="hi", headers=A):
    return client.post(f"/sessions/{sid}/chat", json={"message": text}, headers=headers)


def test_every_route_needs_a_key(client):
    sid = str(uuid.uuid4())
    routes = [("post", "/sessions"), ("get", f"/sessions/{sid}/messages"),
              ("delete", f"/sessions/{sid}"), ("post", f"/sessions/{sid}/chat"),
              ("get", f"/sessions/{sid}/usage"), ("get", "/usage")]
    for method, url in routes:
        assert client.request(method, url).status_code == 401, url
        assert client.request(method, url, headers={"X-API-Key": "bad"}).status_code == 401


def test_chat_persists_messages_and_usage(client, calls):
    sid = new_session(client)
    assert say(client, sid).text == "Hello world"
    rows = client.get(f"/sessions/{sid}/messages", headers=A).json()
    assert [(r["role"], r["content"]) for r in rows] == [("user", "hi"),
                                                        ("assistant", "Hello world")]
    assert rows[1]["tokens"] == 2
    usage = client.get(f"/sessions/{sid}/usage", headers=A).json()
    assert usage["total_tokens"] == 12 and usage["cost_usd"] > 0


def test_sessions_and_keys_are_isolated(client, calls):
    first, second = new_session(client), new_session(client)
    say(client, first, "my name is Asha")
    say(client, second, "what is my name?")
    assert "Asha" not in str(calls[-1])
    assert client.get(f"/sessions/{first}/messages", headers=B).status_code == 404
    assert say(client, first, headers=B).status_code == 404
    assert client.get("/usage", headers=B).json()["messages"] == 0


def test_history_is_sent_to_llm(client, calls):
    sid = new_session(client)
    say(client, sid, "one")
    say(client, sid, "two")
    assert [m["content"] for m in calls[-1][1:]] == ["one", "Hello world", "two"]


def test_sliding_window_drops_oldest():
    history = [{"role": r, "content": c * 400} for r, c in
               [("user", "a"), ("assistant", "b"), ("user", "c")]]
    window = sliding_window(history, 150, "sys")
    assert [m["content"][0] for m in window] == ["s", "c"]


def test_21st_message_is_429_even_after_delete(client, calls):
    sid = new_session(client)
    for _ in range(20):
        assert say(client, sid).status_code == 200
    client.delete(f"/sessions/{sid}", headers=A)
    r = say(client, new_session(client))
    assert r.status_code == 429
    assert r.json() == {"detail": "Rate limit exceeded"}
    assert 0 < int(r.headers["Retry-After"]) <= 3600
    assert say(client, new_session(client, B), headers=B).status_code == 200


def test_parallel_requests_cannot_beat_limit(client, calls):
    sid = new_session(client)
    with ThreadPoolExecutor(10) as pool:
        codes = list(pool.map(lambda _: say(client, sid).status_code, range(30)))
    assert codes.count(200) == 20 and codes.count(429) == 10


def test_delete_removes_session(client, calls):
    sid = new_session(client)
    say(client, sid)
    assert client.delete(f"/sessions/{sid}", headers=A).status_code == 204
    assert client.get(f"/sessions/{sid}/messages", headers=A).status_code == 404


def test_llm_errors_are_retried_then_friendly(client, monkeypatch):
    attempts = []

    class Failing:
        class chat:
            class completions:
                @staticmethod
                async def create(**_):
                    attempts.append(1)
                    raise openai.APIConnectionError(request=httpx.Request("POST", "http://x"))

    monkeypatch.setattr(llm, "get_client", lambda: Failing())
    monkeypatch.setattr(llm, "retry_wait", wait_none())
    r = say(client, new_session(client))
    assert r.status_code == 503 and r.json()["detail"] == llm.FRIENDLY_ERROR
    assert len(attempts) == 3