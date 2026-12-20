"""Settings, read from environment variables or the .env file. Secrets never live in the code."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
WEB_DIR = PROJECT_ROOT / "web"
MODEL_CACHE_DIR = PROJECT_ROOT / ".models"  # the embedding model is downloaded here once

load_dotenv(PROJECT_ROOT / ".env")


def _env(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


@dataclass(frozen=True)
class Settings:
    mongodb_uri: str
    database: str
    data_collection: str
    sessions_collection: str
    chat_log_collection: str
    embedding_model: str
    llm_api_key: str
    llm_base_url: str
    llm_model: str
    bot_name: str
    restaurant_name: str
    admin_password: str = ""  # empty: the admin panel is switched off
    search_top_k: int = 6
    search_min_score: float = 0.55  # similarity below this is treated as "not related"
    history_turns: int = 4  # earlier questions + answers sent to the LLM
    session_ttl_hours: int = 24
    max_message_chars: int = 500
    chat_log_days: int = 7  # the admin's chat log forgets questions after this many days


def load_settings() -> Settings:
    return Settings(
        mongodb_uri=_env("MONGODB_URI"),
        database=_env("MONGODB_DATABASE", "restaurant_demo"),
        data_collection=_env("MONGODB_COLLECTION", "restaurant_data"),
        sessions_collection=_env("MONGODB_SESSIONS_COLLECTION", "demo_chat_sessions"),
        chat_log_collection=_env("MONGODB_CHAT_LOG_COLLECTION", "demo_chat_log"),
        embedding_model=_env("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5"),
        llm_api_key=_env("GROQ_API_KEY"),
        llm_base_url=_env("LLM_BASE_URL", "https://api.groq.com/openai/v1"),
        llm_model=_env("LLM_MODEL", "openai/gpt-oss-120b"),
        bot_name=_env("BOT_NAME", "Zara"),
        restaurant_name=_env("RESTAURANT_NAME", "Demo Tandoor"),
        admin_password=_env("ADMIN_PASSWORD"),
    )
