import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config
from app.auth import require_api_key
from app.db import get_db
from app.memory import sliding_window
from app.models import ChatSession, Message
from app.schemas import MessageOut, SessionOut

router = APIRouter()


def load_context(db: Session, session_id: uuid.UUID) -> list[dict]:
    """Full history from the database, trimmed by the sliding window."""
    rows = db.scalars(select(Message).where(Message.session_id == session_id)
                      .order_by(Message.id)).all()
    history = [{"role": m.role, "content": m.content} for m in rows]
    return sliding_window(history, config.MAX_HISTORY_TOKENS, config.SYSTEM_PROMPT)


def owned_session(db: Session, session_id: uuid.UUID, key_hash: str) -> ChatSession:
    session = db.get(ChatSession, session_id)
    # Same 404 for "missing" and "someone else's", so ids cannot be probed
    if session is None or session.api_key_hash != key_hash:
        raise HTTPException(404, "Session not found")
    return session


@router.post("/sessions", response_model=SessionOut, status_code=201)
def create_session(key: str = Depends(require_api_key), db: Session = Depends(get_db)):
    session = ChatSession(api_key_hash=key)
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


@router.get("/sessions", response_model=list[SessionOut])
def list_sessions(key: str = Depends(require_api_key), db: Session = Depends(get_db)):
    return db.scalars(select(ChatSession).where(ChatSession.api_key_hash == key)
                      .order_by(ChatSession.created_at.desc())).all()


@router.get("/sessions/{session_id}/messages", response_model=list[MessageOut])
def list_messages(session_id: uuid.UUID, key: str = Depends(require_api_key),
                  db: Session = Depends(get_db)):
    owned_session(db, session_id, key)
    return db.scalars(select(Message).where(Message.session_id == session_id)
                      .order_by(Message.id)).all()


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(session_id: uuid.UUID, key: str = Depends(require_api_key),
                   db: Session = Depends(get_db)):
    db.delete(owned_session(db, session_id, key)) # messages cascade
    db.commit()
    return Response(status_code=204)