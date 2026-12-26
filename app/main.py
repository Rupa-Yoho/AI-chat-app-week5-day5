from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import config, chat, models, usage_model # noqa: F401 (registers the tables)
from app.auth import require_api_key
from app.db import Base, engine
from app.routes import router


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    yield


# Built-in docs pages are off because every route must require a key
app = FastAPI(title="AI Chat", lifespan=lifespan, docs_url=None, redoc_url=None,
              openapi_url=None)
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS,
                   allow_methods=["GET", "POST", "DELETE"],
                   allow_headers=["X-API-Key", "Content-Type"],
                   expose_headers=["Retry-After"])
app.include_router(router, dependencies=[Depends(require_api_key)])
app.include_router(chat.router, dependencies=[Depends(require_api_key)])