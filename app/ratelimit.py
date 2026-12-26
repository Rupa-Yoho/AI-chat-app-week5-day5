"""Database-backed sliding one-hour rate limit, per API key."""
import math
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import config
from app.usage_model import UsageLog

WINDOW = timedelta(hours=1)


def check_rate_limit(db: Session, key_hash: str) -> None:
    """Raise 429 if the key is over its limit.

    The caller must insert the UsageLog row and commit in the same transaction.
    The advisory lock is held until then, so parallel requests cannot slip past.
    """
    db.execute(select(func.pg_advisory_xact_lock(func.hashtext(key_hash))))
    now = db.scalar(select(func.clock_timestamp()))
    recent = db.scalars(
        select(UsageLog.created_at)
        .where(UsageLog.api_key_hash == key_hash, UsageLog.created_at > now - WINDOW)
        .order_by(UsageLog.created_at.desc())
        .limit(config.RATE_LIMIT_PER_HOUR)
    ).all()
    if len(recent) >= config.RATE_LIMIT_PER_HOUR:
        retry_after = max(1, math.ceil((recent[-1] + WINDOW - now).total_seconds()))
        db.rollback()
        raise HTTPException(429, "Rate limit exceeded",
                            headers={"Retry-After": str(retry_after)})