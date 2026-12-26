import hashlib
import secrets

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

from app import config

header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(key: str | None = Security(header)) -> str:
    """Return a hash of the caller's key; raw keys are never stored."""
    if key and any(secrets.compare_digest(key.encode(), k.encode()) for k in config.API_KEYS):
        return hashlib.sha256(key.encode()).hexdigest()
    raise HTTPException(status_code=401, detail="Invalid or missing API key")