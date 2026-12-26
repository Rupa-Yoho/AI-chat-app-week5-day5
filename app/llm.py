"""LLM streaming with tenacity retries."""
import logging

import openai
from tenacity import AsyncRetrying, retry_if_exception_type, stop_after_attempt, wait_exponential

from app import config

log = logging.getLogger(__name__)

FRIENDLY_ERROR = "Sorry, the assistant is unavailable right now. Please try again shortly."

# Temporary failures worth retrying. Bad keys or bad requests fail immediately.
RETRYABLE = (openai.APIConnectionError, openai.RateLimitError, openai.InternalServerError)

retry_wait = wait_exponential(multiplier=1, min=1, max=8)


def get_client() -> openai.AsyncOpenAI:
    # max_retries=0 so tenacity is the only retry layer
    return openai.AsyncOpenAI(api_key=config.LLM_API_KEY or "missing",
                              base_url=config.LLM_BASE_URL, max_retries=0, timeout=30)


async def open_stream(messages: list[dict]):
    """Start a streaming completion. Only this step is retried: once text has
    reached the client, retrying would duplicate it."""
    client = get_client()
    async for attempt in AsyncRetrying(stop=stop_after_attempt(3), wait=retry_wait,
                                       retry=retry_if_exception_type(RETRYABLE), reraise=True):
        with attempt:
            return await client.chat.completions.create(
                model=config.LLM_MODEL, messages=messages, stream=True,
                stream_options={"include_usage": True})