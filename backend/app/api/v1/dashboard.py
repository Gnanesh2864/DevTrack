"""Dashboard analytics endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.core.dependencies import RedisManager, get_current_user, get_database, get_redis
from app.schemas.domain import DashboardOverviewResponse
from app.services.dashboard_service import DashboardService

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/overview", response_model=DashboardOverviewResponse)
def get_dashboard_overview(
    workspace_id: str = Query(...),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> DashboardOverviewResponse:
    service = DashboardService(db, redis_mgr)
    return DashboardOverviewResponse(**service.get_overview(current_user, workspace_id))
