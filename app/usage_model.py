from datetime import datetime
from decimal import Decimal
import uuid

from sqlalchemy import BigInteger, DateTime, Index, Integer, Numeric, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def _created_at():
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class UsageLog(Base):
    """One row per accepted chat message: drives rate limiting and cost tracking.

    It has no foreign key to sessions on purpose, so deleting a session does not
    reset the rate limit or erase what was spent.
    """
    __tablename__ = "usage_log"
    __table_args__ = (Index("ix_usage_key_time", "api_key_hash", "created_at"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    api_key_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    session_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cost_usd: Mapped[Decimal] = mapped_column(Numeric(12, 8), nullable=False, default=0)
    created_at: Mapped[datetime] = _created_at()