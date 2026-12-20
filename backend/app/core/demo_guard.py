"""Guards for the shared public demo account (`demo_user`).

1. Sliding-window rate limiter on `POST /api/v1/inquiries/analyze` so a public
   demo deployment cannot be abused to drain server LLM quota or CPU.
2. Delete protection for pre-seeded sample SKUs and policy documents so one
   visitor cannot wipe the demo catalog for the next visitor.
"""

from collections import deque
import time

from fastapi import HTTPException, status

DEMO_OWNER_ID = "demo_user"

PROTECTED_DEMO_SKUS: frozenset[str] = frozenset(
    {
        "LED-WP-50W",
        "LED-WP-100W",
        "LED-HB-150W",
        "LED-SL-60W",
        "LED-TP-40W",
        "PPS-500W-LFP",
        "PPS-1000W-LFP",
        "PPS-2000W-LFP",
        "SOL-100W-FOLD",
        "SOL-200W-FOLD",
    }
)

PROTECTED_DEMO_DOCS: frozenset[str] = frozenset(
    {
        "Certifications_and_Compliance_Guide.md",
        "Lead_Time_OEM_and_Samples_Policy.md",
        "Payment_Warranty_and_Incoterms.md",
    }
)


class SlidingWindowRateLimiter:
    """Thread/async-safe in-process sliding-window rate limiter."""

    def __init__(self, window_seconds: int = 3600) -> None:
        self.window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = {}

    def check_and_record(self, key: str, max_requests: int) -> None:
        if max_requests <= 0:
            return
        now = time.monotonic()
        cutoff = now - self.window_seconds
        bucket = self._buckets.setdefault(key, deque())
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if len(bucket) >= max_requests:
            retry_after = max(1, int(bucket[0] + self.window_seconds - now))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    f"Demo rate limit reached ({max_requests} requests/hour). "
                    f"Please retry in {retry_after}s or use your own API key."
                ),
                headers={"Retry-After": str(retry_after)},
            )
        bucket.append(now)

    def reset(self) -> None:
        self._buckets.clear()


demo_analyze_limiter = SlidingWindowRateLimiter(window_seconds=3600)


def enforce_demo_analyze_rate_limit(
    owner_id: str,
    *,
    has_byok: bool,
    server_limit: int,
    byok_limit: int,
) -> None:
    if owner_id != DEMO_OWNER_ID:
        return
    bucket_key = f"{owner_id}:{'byok' if has_byok else 'server'}"
    limit = byok_limit if has_byok else server_limit
    demo_analyze_limiter.check_and_record(bucket_key, limit)


def ensure_demo_sku_deletable(owner_id: str, sku: str) -> None:
    if owner_id == DEMO_OWNER_ID and sku in PROTECTED_DEMO_SKUS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Sample demo SKU '{sku}' is protected from deletion. "
                "You can create and delete your own custom SKUs."
            ),
        )


def ensure_demo_doc_deletable(owner_id: str, filename: str) -> None:
    if owner_id == DEMO_OWNER_ID and filename in PROTECTED_DEMO_DOCS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Sample demo document '{filename}' is protected from deletion. "
                "You can upload and delete your own documents."
            ),
        )
