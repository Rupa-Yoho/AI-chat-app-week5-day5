from app.db import SessionLocal
from app.models import Message
from app.routes import load_context
from tests.conftest import A, B


def test_key_required(client):
    assert client.post("/sessions").status_code == 401


def test_create_read_delete(client):
    sid = client.post("/sessions", headers=A).json()["id"]
    with SessionLocal() as db:
        db.add(Message(session_id=sid, role="user", content="hi", tokens=1))
        db.commit()
        assert [m["content"] for m in load_context(db, sid)[1:]] == ["hi"]
    url = f"/sessions/{sid}/messages"
    assert client.get(url, headers=A).json()[0]["content"] == "hi"
    assert client.get(url, headers=B).status_code == 404
    assert client.delete(f"/sessions/{sid}", headers=A).status_code == 204
    assert client.get(url, headers=A).status_code == 404