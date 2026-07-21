"""
Single place that decides which LLM/embedding provider backs every LlamaIndex
component in the app (Gemini -> Groq -> OpenRouter -> Mock). Every service
module should call configure_llama_index() once at startup instead of
building its own client.
"""
import logging
from typing import Optional

from llama_index.core import Settings as LlamaSettings

from app.config.settings import settings

logger = logging.getLogger(__name__)

_llm = None
_embed_model = None


def build_llm(provider: str):
    """Constructs a fresh LLM client for the given provider, bypassing the
    priority fallback and the module-level cache. Used by get_llm() for the
    app's default provider, and directly by scripts/check_llm_connections.py
    to test each configured provider independently."""
    if provider == "gemini":
        logger.info("Using Gemini LLM (%s)", settings.gemini_model)
        from llama_index.llms.gemini import Gemini

        return Gemini(
            model=settings.gemini_model,
            api_key=settings.gemini_api_key,
            temperature=settings.llm_temperature,
        )

    if provider == "groq":
        logger.info("Using Groq LLM (%s)", settings.groq_model)
        from llama_index.llms.groq import Groq

        return Groq(
            model=settings.groq_model,
            api_key=settings.groq_api_key,
            temperature=settings.llm_temperature,
        )

    if provider == "openrouter":
        logger.info("Using OpenRouter LLM (%s)", settings.openrouter_model)
        from llama_index.llms.openrouter import OpenRouter

        return OpenRouter(
            model=settings.openrouter_model,
            api_key=settings.openrouter_api_key,
            temperature=settings.llm_temperature,
        )

    logger.warning("No GEMINI_API_KEY, GROQ_API_KEY, or OPENROUTER_API_KEY set. Falling back to MockLLM.")
    from llama_index.core.llms.mock import MockLLM

    return MockLLM(max_tokens=256)


def get_llm(provider: Optional[str] = None):
    """provider=None uses the app-wide default priority (Gemini > Groq >
    OpenRouter > Mock) and caches the result. Pass an explicit provider name
    to bypass both the priority order and the cache."""
    global _llm

    if provider is not None:
        return build_llm(provider)

    if _llm is not None:
        return _llm

    if settings.gemini_api_key:
        _llm = build_llm("gemini")
    elif settings.groq_api_key:
        _llm = build_llm("groq")
    elif settings.openrouter_api_key:
        _llm = build_llm("openrouter")
    else:
        _llm = build_llm("mock")

    return _llm


def get_embed_model():
    global _embed_model
    if _embed_model is not None:
        return _embed_model

    if settings.gemini_api_key:
        logger.info("Using Gemini embedding model (%s)", settings.gemini_embed_model)
        from llama_index.embeddings.gemini import GeminiEmbedding

        _embed_model = GeminiEmbedding(
            model_name=settings.gemini_embed_model,
            api_key=settings.gemini_api_key,
        )
    else:
        # TODO: neither Groq nor OpenRouter expose an embedding endpoint. If running
        # without a Gemini key, wire a dedicated embedding provider here before real
        # ingestion is needed.
        logger.warning("No Gemini key available for embeddings. Falling back to MockEmbedding.")
        from llama_index.core.embeddings.mock_embed_model import MockEmbedding

        _embed_model = MockEmbedding(embed_dim=768)

    return _embed_model


def configure_llama_index():
    """Populates llama_index's global Settings.llm / .embed_model. Call once at startup."""
    LlamaSettings.llm = get_llm()
    LlamaSettings.embed_model = get_embed_model()
    return LlamaSettings.llm, LlamaSettings.embed_model
