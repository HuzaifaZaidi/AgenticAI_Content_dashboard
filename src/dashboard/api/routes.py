"""API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from dashboard.api.schemas import SessionConfigOut
from dashboard.api.sessions import SessionState, require_session

router = APIRouter(prefix="/api")


@router.post("/session")
def create_session(request: Request) -> dict[str, str]:
    return {"token": request.app.state.sessions.create()}


@router.get("/session/config", response_model=SessionConfigOut)
def get_session_config(
    request: Request,
    session: SessionState = Depends(require_session),
) -> SessionConfigOut:
    settings = request.app.state.settings
    return SessionConfigOut(
        configured=bool(session.api_key),
        model=session.model or settings.deepseek_model,
        base_url=settings.deepseek_base_url,
    )
