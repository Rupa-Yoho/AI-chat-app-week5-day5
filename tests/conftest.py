import os

# Tests wipe their tables, so they use a separate database
os.environ["DATABASE_URL"] = os.getenv(
    "TEST_DATABASE_URL", "postgresql+psycopg2://chat:chat@localhost:5432/chatdb_test")
os.environ["API_KEYS"] = "key-a,key-b"
os.environ["RATE_LIMIT_PER_HOUR"] = "20"
os.environ["INPUT_PRICE_PER_1M"] = "0.15"
os.environ["OUTPUT_PRICE_PER_1M"] = "0.60"
from types import SimpleNamespace as NS

import pytest
from fastapi.testclient import TestClient

from app import llm
from app.db import Base, engine
from app.main import app


def chunk(text=None, usage=None):
    choices = [NS(delta=NS(content=text))] if text is not None else []
    return NS(choices=choices, usage=usage)


@pytest.fixture
def calls(monkeypatch):
    """Replace the LLM with a fake and record the context sent to it."""
    seen = []

    async def fake_open_stream(messages):
        seen.append(messages)

        async def gen():
            yield chunk("Hello ")
            yield chunk("world")
            yield chunk(usage=NS(prompt_tokens=10, completion_tokens=2))
        return gen()

    monkeypatch.setattr(llm, "open_stream", fake_open_stream)
    return seen


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    with TestClient(app) as c:
        yield c


A = {"X-API-Key": "key-a"}
B = {"X-API-Key": "key-b"}