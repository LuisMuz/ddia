from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import SessionDep, SettingsDep
from app.api.schemas import Dashboard
from app.services import dashboard as dashboard_service

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard", response_model=Dashboard, operation_id="getDashboard")
def get_dashboard(session: SessionDep, settings: SettingsDep) -> Dashboard:
    return dashboard_service.dashboard(session, settings)
