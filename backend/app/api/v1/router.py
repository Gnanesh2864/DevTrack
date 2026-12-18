"""Aggregated API v1 router and health endpoint."""

from fastapi import APIRouter

from app.api.v1 import (
    activities,
    auth,
    comments,
    dashboard,
    members,
    projects,
    tasks,
    users,
    workspaces,
)
from app.database.mongodb import mongo_manager
from app.database.redis import redis_manager
from app.schemas.common import HealthResponse

api_router = APIRouter()


@api_router.get("/health", response_model=HealthResponse, tags=["Health"])
def health_check() -> HealthResponse:
    mongo_ok = mongo_manager.ping()
    redis_ok = redis_manager.ping()
    overall = "ok" if (mongo_ok and redis_ok) else "degraded"
    return HealthResponse(
        status=overall,
        mongodb="connected" if mongo_ok else "unavailable",
        redis="connected" if redis_ok else "degraded",
    )


api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(workspaces.router)
api_router.include_router(members.router)
api_router.include_router(projects.router)
api_router.include_router(tasks.router)
api_router.include_router(comments.router)
api_router.include_router(activities.router)
api_router.include_router(dashboard.router)
