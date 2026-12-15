from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.health import router as health_router
from app.api.v1.inquiries import router as inquiries_router
from app.api.v1.knowledge import router as knowledge_router
from app.api.v1.products import router as products_router
from app.api.v1.quotes import router as quotes_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(products_router)
api_router.include_router(knowledge_router)
api_router.include_router(inquiries_router)
api_router.include_router(quotes_router)
api_router.include_router(dashboard_router)
