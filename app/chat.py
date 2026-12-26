import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app import config, llm
from app.auth import require_api_key
from app.db import SessionLocal, get_db
from app.memory import count_tokens
from app.models import ChatSession, Message
from app.ratelimit import check_rate_limit
from app.routes import load_context, owned_session
from app.schemas import ChatIn, Usage
from app.usage import totals
from app.usage_model import UsageLog

log = logging.getLogger(__name__)
router = APIRouter()


@router.get("/sessions/{session_id}/usage", response_model=Usage)
def session_usage(session_id: uuid.UUID, key: str = Depends(require_api_key),
                  db: Session = Depends(get_db)):
    owned_session(db, session_id, key)
    return totals(db, UsageLog.session_id == session_id)


@router.get("/usage", response_model=Usage)
def key_usage(key: str = Depends(require_api_key), db: Session = Depends(get_db)):
    return totals(db, UsageLog.api_key_hash == key)


def prepare_turn(session_id: uuid.UUID, key: str, text: str) -> tuple[int, list[dict]]:
    """Check access and limit, store the user message, build the LLM context."""
    with SessionLocal() as db:
        owned_session(db, session_id, key)
        check_rate_limit(db, key)
        usage = UsageLog(api_key_hash=key, session_id=session_id)
        db.add(usage)
        db.add(Message(session_id=session_id, role="user", content=text,
                       tokens=count_tokens(text)))
        db.commit()
        return usage.id, load_context(db, session_id)


def save_answer(session_id: uuid.UUID, usage_id: int, context: list[dict],
                answer: str, reported) -> None:
    """Store the answer and token usage. Estimates if the provider sent none."""
    if reported:
        prompt, completion = reported.prompt_tokens, reported.completion_tokens
    else:
        prompt = sum(count_tokens(m["content"]) + 4 for m in context)
        completion = count_tokens(answer) if answer else 0
    with SessionLocal() as db:
        usage = db.get(UsageLog, usage_id)
        usage.prompt_tokens, usage.completion_tokens = prompt, completion
        usage.cost_usd = (prompt * config.INPUT_PRICE_PER_1M
                          + completion * config.OUTPUT_PRICE_PER_1M) / 1_000_000
        # The session may have been deleted while we were streaming
        if answer and db.get(ChatSession, session_id, with_for_update=True):
            db.add(Message(session_id=session_id, role="assistant", content=answer,
                           tokens=completion))
        db.commit()


@router.post("/sessions/{session_id}/chat")
async def chat(session_id: uuid.UUID, body: ChatIn, key: str = Depends(require_api_key)):
    usage_id, context = await run_in_threadpool(prepare_turn, session_id, key, body.message)
    try:
        stream = await llm.open_stream(context) # before responding, so we can send 503
    except Exception:
        log.exception("LLM call failed")
        raise HTTPException(503, llm.FRIENDLY_ERROR)

    async def generate():
        parts: list[str] = []
        reported = None
        try:
            async for chunk in stream:
                if chunk.usage:
                    reported = chunk.usage
                if chunk.choices and chunk.choices[0].delta.content:
                    parts.append(chunk.choices[0].delta.content)
                    yield parts[-1]
        except Exception:
            log.exception("LLM stream broke")
            yield f"\n\n[{llm.FRIENDLY_ERROR}]"
        finally:
            # Deliberately synchronous: also runs if the client disconnects,
            # where an await would be cancelled and the partial answer lost.
            save_answer(session_id, usage_id, context,
                        "".join(parts).replace("\x00", ""), reported)

    return StreamingResponse(generate(), media_type="text/plain; charset=utf-8",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})