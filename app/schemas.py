import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    created_at: datetime


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    session_id: uuid.UUID
    role: str
    content: str
    tokens: int
    created_at: datetime


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=8000)

    @field_validator("message")
    @classmethod
    def clean(cls, v: str) -> str:
        if not v.strip() or "\x00" in v: # PostgreSQL text cannot hold NUL
            raise ValueError("message must be non-blank text")
        return v


class Usage(BaseModel):
    messages: int
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cost_usd: float