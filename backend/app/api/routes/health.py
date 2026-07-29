from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.db.session import get_db_session

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Health status returned to platform clients."""

    status: str
    application: str
    version: str
    database: str


@router.get("/health", response_model=HealthResponse, summary="Check service health")
async def health_check(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> HealthResponse:
    """Report API and database availability."""
    database_status = "connected"
    try:
        await session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        database_status = "disconnected"

    settings = get_settings()
    return HealthResponse(
        status="healthy" if database_status == "connected" else "degraded",
        application=settings.project_name,
        version=settings.app_version,
        database=database_status,
    )

