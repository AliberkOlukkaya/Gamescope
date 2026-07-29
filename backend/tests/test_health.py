from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.main import app


async def override_db_session() -> AsyncGenerator[AsyncMock, None]:
    session = AsyncMock(spec=AsyncSession)
    yield session


def test_health_endpoint() -> None:
    app.dependency_overrides[get_db_session] = override_db_session
    try:
        response = TestClient(app).get("/api/v1/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "application": "GameScope Intelligence Platform API",
        "version": "0.1.0",
        "database": "connected",
    }

