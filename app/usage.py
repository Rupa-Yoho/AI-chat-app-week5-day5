from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.usage_model import UsageLog
from app.schemas import Usage


def totals(db: Session, *filters) -> Usage:
    n, prompt, completion, cost = db.execute(
        select(func.count(UsageLog.id),
               func.coalesce(func.sum(UsageLog.prompt_tokens), 0),
               func.coalesce(func.sum(UsageLog.completion_tokens), 0),
               func.coalesce(func.sum(UsageLog.cost_usd), 0)).where(*filters)
    ).one()
    return Usage(messages=n, prompt_tokens=prompt, completion_tokens=completion,
                 total_tokens=prompt + completion, cost_usd=float(cost))