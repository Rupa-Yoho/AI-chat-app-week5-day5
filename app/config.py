import os

from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg2://chat:chat@localhost:5432/chatdb")
API_KEYS = [k.strip() for k in os.getenv("API_KEYS", "").split(",") if k.strip()]

LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")

SYSTEM_PROMPT = os.getenv("SYSTEM_PROMPT", "You are a helpful assistant.")
MAX_HISTORY_TOKENS = int(os.getenv("MAX_HISTORY_TOKENS", "3000"))
RATE_LIMIT_PER_HOUR = int(os.getenv("RATE_LIMIT_PER_HOUR", "20"))

INPUT_PRICE_PER_1M = float(os.getenv("INPUT_PRICE_PER_1M", "0.15"))
OUTPUT_PRICE_PER_1M = float(os.getenv("OUTPUT_PRICE_PER_1M", "0.60"))

CORS_ORIGINS=[o.strip() for o in os.getenv("CORS_ORIGINS","http://localhost:5500,http://127.0.0.1.5500").split(",") if o.strip()]
