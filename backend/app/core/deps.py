from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db


async def get_current_user() -> str:
    """Placeholder auth dependency for MVP.

    Returns a fixed demo user ID. In Phase 5 (T5.1), replace this implementation
    with JWT verification without changing route signatures.
    """
    return "demo_user"


CurrentUser = Annotated[str, Depends(get_current_user)]
DbSession = Annotated[AsyncSession, Depends(get_db)]
