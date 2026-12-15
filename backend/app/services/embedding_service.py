import logging
from typing import Any

from openai import AsyncOpenAI

from app.core.config import settings

logger = logging.getLogger(__name__)

_PLACEHOLDER_KEYS = {"", "sk-your-embedding-api-key", "your-api-key"}


def is_embedding_configured() -> bool:
    return settings.embedding_api_key.strip() not in _PLACEHOLDER_KEYS


def build_product_embedding_text(
    sku: str,
    name_en: str,
    name_zh: str,
    specs: dict[str, Any] | None = None,
    hs_code: str | None = None,
) -> str:
    parts = [f"SKU: {sku}", f"Product: {name_en}", f"品名: {name_zh}"]
    if specs:
        spec_pairs = [
            f"{k}: {', '.join(map(str, v)) if isinstance(v, list) else v}"
            for k, v in specs.items()
        ]
        parts.append("Specs: " + "; ".join(spec_pairs))
    if hs_code:
        parts.append(f"HS Code: {hs_code}")
    return " | ".join(parts)


async def embed_texts(texts: list[str]) -> list[list[float]] | None:
    """Generate semantic embeddings via the decoupled OpenAI-compatible Embedding API.

    Returns None when EMBEDDING_API_KEY is not configured so local dev & tests
    never block CRUD operations.
    """
    if not texts:
        return []

    if not is_embedding_configured():
        logger.warning(
            "EMBEDDING_API_KEY is not configured; skipping embedding generation."
        )
        return None

    client = AsyncOpenAI(
        api_key=settings.embedding_api_key,
        base_url=settings.embedding_base_url,
    )
    try:
        response = await client.embeddings.create(
            model=settings.embedding_model,
            input=texts,
        )
        ordered = sorted(response.data, key=lambda item: item.index)
        return [list(item.embedding) for item in ordered]
    except Exception:
        logger.exception("Failed to generate embeddings from %s", settings.embedding_base_url)
        return None
    finally:
        await client.close()


async def embed_text(text: str) -> list[float] | None:
    vectors = await embed_texts([text])
    if not vectors:
        return None
    return vectors[0]
