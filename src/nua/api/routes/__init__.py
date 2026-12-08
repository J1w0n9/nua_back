from fastapi import APIRouter

from . import health, plays, reports

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(plays.router)
api_router.include_router(reports.router)

__all__ = [
    'api_router'
]
