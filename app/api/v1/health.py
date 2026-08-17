from fastapi import APIRouter
from redis import Redis

from app.celery_app import celery_app
from app.core.config import settings

router = APIRouter(
    prefix="",
    tags=["Health"],
)


@router.get("/")
async def root():
    """
    Root endpoint.
    """
    return {
        "message": "Claim Settlement Reconciliation API"
    }


@router.get("/health")
async def health():
    """
    Health Check Endpoint.
    """
    redis_status = _redis_status()
    celery_status = _celery_status()

    return {
        "api_status": "healthy",
        "redis_status": redis_status,
        "celery_status": celery_status,
        "version": settings.VERSION,
    }


def _redis_status() -> str:
    try:
        client = Redis.from_url(
            settings.REDIS_URL,
            socket_connect_timeout=1,
            socket_timeout=1,
        )
        client.ping()
        return "healthy"
    except Exception:
        return "unavailable"


def _celery_status() -> str:
    try:
        response = celery_app.control.ping(timeout=1)
        return "healthy" if response else "unavailable"
    except Exception:
        return "unavailable"
