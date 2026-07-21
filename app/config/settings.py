"""
Central runtime configuration, read once from environment variables (.env).
"""
import os
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    gemini_api_key: Optional[str] = os.getenv("GEMINI_API_KEY")
    groq_api_key: Optional[str] = os.getenv("GROQ_API_KEY")
    openrouter_api_key: Optional[str] = os.getenv("OPENROUTER_API_KEY")
    database_url: Optional[str] = os.getenv("DATABASE_URL")
    rag_docs_path: Optional[str] = os.getenv("RAG_DOCS_PATH")

    # NOTE: "models/gemini-2.0-flash" and "models/text-embedding-004" return a
    # hard 0-quota 429 on this project's Gemini API key. These two are
    # confirmed working against the same key as of 2026-07-17.
    gemini_model: str = os.getenv("GEMINI_MODEL", "models/gemini-flash-lite-latest")
    gemini_embed_model: str = os.getenv("GEMINI_EMBED_MODEL", "models/gemini-embedding-001")
    groq_model: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    # NOTE: OpenRouter free-tier model slugs churn and get upstream-rate-limited
    # often (meta-llama/llama-3.3-70b-instruct:free and qwen3-next-80b:free both
    # 429'd in testing). openai/gpt-oss-20b:free responded cleanly and supports
    # tool calling, confirmed against this project's key as of 2026-07-17.
    openrouter_model: str = os.getenv("OPENROUTER_MODEL", "openai/gpt-oss-20b:free")
    llm_temperature: float = float(os.getenv("LLM_TEMPERATURE", "0.0"))


settings = Settings()
