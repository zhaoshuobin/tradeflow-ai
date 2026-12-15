from dataclasses import dataclass
import logging

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

_PLACEHOLDER_KEYS = {"", "sk-your-rerank-api-key", "sk-your-embedding-api-key", "your-api-key"}


@dataclass(frozen=True)
class RerankResult:
    index: int
    relevance_score: float


def _resolve_rerank_api_key() -> str:
    explicit = settings.rerank_api_key.strip()
    if explicit not in _PLACEHOLDER_KEYS:
        return explicit
    return ""


def is_rerank_configured() -> bool:
    return bool(_resolve_rerank_api_key())


async def rerank_documents(
    query: str,
    documents: list[str],
    top_n: int = 5,
    timeout_seconds: float = 12.0,
) -> list[RerankResult] | None:
    """Call Cross-Encoder Rerank API (SiliconFlow / Cohere / Jina compatible).

    Returns None when RERANK_API_KEY is not configured or on API failure so
    hybrid_search gracefully keeps its RRF ranking without failing.
    """
    if not query.strip() or not documents:
        return None

    api_key = _resolve_rerank_api_key()
    if not api_key:
        return None

    payload = {
        "model": settings.rerank_model,
        "query": query,
        "documents": documents,
        "top_n": min(top_n, len(documents)),
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            response = await client.post(
                settings.rerank_base_url,
                json=payload,
                headers=headers,
            )
            response.raise_for_status()
            data = response.json()

        raw_results = data.get("results", [])
        parsed: list[RerankResult] = []
        for item in raw_results:
            idx = int(item["index"])
            score = float(item["relevance_score"])
            if 0 <= idx < len(documents):
                parsed.append(RerankResult(index=idx, relevance_score=round(score, 6)))

        parsed.sort(key=lambda r: -r.relevance_score)
        return parsed or None
    except Exception:
        logger.warning(
            "Cross-Encoder Rerank request to %s failed; falling back to RRF ranking.",
            settings.rerank_base_url,
            exc_info=True,
        )
        return None
