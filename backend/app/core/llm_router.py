from typing import Any, Literal

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_groq import ChatGroq

from app.core.config import get_settings

LLMTier = Literal["prose_dialectic", "long_context", "fast_util"]


def _groq_model(model_name: str, temperature: float = 0.2, reasoning_effort: str | None = None) -> ChatGroq:
    settings = get_settings()
    kwargs: dict[str, Any] = {
        "model": model_name,
        "api_key": settings.GROQ_API_KEY,
        "temperature": temperature,
    }
    if reasoning_effort:
        kwargs["reasoning_effort"] = reasoning_effort
    return ChatGroq(**kwargs)


def _gemini_model(model_name: str = "gemini-3.5-flash-lite", temperature: float = 0.2) -> ChatGoogleGenerativeAI:
    settings = get_settings()
    kwargs: dict[str, Any] = {
        "model": model_name,
        "google_api_key": settings.GEMINI_API_KEY,
    }
    if "3.5" not in model_name:
        kwargs["temperature"] = temperature
    return ChatGoogleGenerativeAI(**kwargs)


def get_llm_pair(tier: LLMTier, temperature: float = 0.2) -> tuple[BaseChatModel, BaseChatModel]:
    """Return (primary_model, fallback_model) using Groq + Gemini only.

    - prose_dialectic: Groq openai/gpt-oss-120b -> fallback gemini-3.5-flash-lite
    - long_context:    gemini-3.5-flash-lite    -> fallback Groq openai/gpt-oss-120b
    - fast_util:       Groq openai/gpt-oss-20b (reasoning_effort="low") -> fallback gemini-3.5-flash-lite
    """
    if tier == "prose_dialectic":
        return (
            _groq_model("openai/gpt-oss-120b", temperature=temperature),
            _gemini_model("gemini-3.5-flash-lite", temperature=temperature),
        )
    if tier == "long_context":
        return (
            _gemini_model("gemini-3.5-flash-lite", temperature=temperature),
            _groq_model("openai/gpt-oss-120b", temperature=temperature),
        )
    if tier == "fast_util":
        return (
            _groq_model("openai/gpt-oss-20b", temperature=temperature, reasoning_effort="low"),
            _gemini_model("gemini-3.5-flash-lite", temperature=temperature),
        )
    raise ValueError(f"Unsupported LLM tier: {tier}")


def get_llm_with_fallback(tier: LLMTier, temperature: float = 0.2) -> BaseChatModel:
    """Return a LangChain runnable configured with automatic fallback."""
    primary, fallback = get_llm_pair(tier, temperature=temperature)
    return primary.with_fallbacks([fallback])


def get_embeddings_model() -> GoogleGenerativeAIEmbeddings:
    """Return Google gemini-embedding-001 configured for 768 dimensions."""
    settings = get_settings()
    return GoogleGenerativeAIEmbeddings(
        model="models/gemini-embedding-001",
        google_api_key=settings.GEMINI_API_KEY,
        output_dimensionality=768,
    )


def extract_text_content(content: Any) -> str:
    """Normalize LangChain AIMessage.content across Groq (str) and Gemini 3.5 (content blocks)."""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text", "")))
        return "\n".join(p for p in parts if p).strip()
    return str(content or "").strip()
