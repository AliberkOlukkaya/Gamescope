from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes.games import (
    get_player_count_collection_service,
    get_price_collection_service,
    get_rawg_enrichment_service,
    get_steam_sync_service,
)
from app.db.session import get_db_session
from app.main import app
from app.models.game import Game
from app.models.price import GamePriceHistory
from app.models.player import GamePlayerHistory
from app.schemas.game import GameSyncResult
from app.schemas.rawg import RawgEnrichmentResult
from app.schemas.price import PriceCollectionResult
from app.schemas.player import PlayerCountCollectionResult


class StubSyncService:
    async def sync(self) -> GameSyncResult:
        return GameSyncResult(source="steam", received=3, normalized=2, saved=2)


def test_sync_steam_games_endpoint() -> None:
    app.dependency_overrides[get_steam_sync_service] = lambda: StubSyncService()
    try:
        response = TestClient(app).post("/api/v1/games/sync/steam")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {
        "source": "steam",
        "received": 3,
        "normalized": 2,
        "saved": 2,
    }


class StubRawgService:
    async def enrich(self, batch_size: int) -> RawgEnrichmentResult:
        assert batch_size == 10
        return RawgEnrichmentResult(
            processed=10,
            matched=7,
            unmatched=1,
            review_needed=1,
            updated=7,
            failed=1,
        )


def test_rawg_enrichment_endpoint_accepts_batch_size() -> None:
    app.dependency_overrides[get_rawg_enrichment_service] = lambda: StubRawgService()
    try:
        response = TestClient(app).post("/api/v1/games/enrich/rawg?batch_size=10")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {
        "processed": 10,
        "matched": 7,
        "unmatched": 1,
        "review_needed": 1,
        "updated": 7,
        "failed": 1,
    }


def test_list_games_endpoint_supports_pagination_search_and_source() -> None:
    game = Game(id=uuid4(), source="steam", external_id="620", name="Portal 2")
    session = AsyncMock(spec=AsyncSession)
    session.scalar.return_value = 1
    rows = Mock()
    rows.all.return_value = [(game, None, None, None)]
    session.execute.return_value = rows

    async def override_session() -> AsyncGenerator[AsyncMock, None]:
        yield session

    app.dependency_overrides[get_db_session] = override_session
    try:
        response = TestClient(app).get(
            "/api/v1/games?page=1&page_size=10&search=Portal&source=steam"
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {
        "items": [
            {
                "id": str(game.id),
                "source": "steam",
                "external_id": "620",
                "name": "Portal 2",
                "latest_player_count": None,
                "player_count_updated_at": None,
                "enrichment_status": None,
                "confidence": None,
                "rawg": None,
                "price": None,
            }
        ],
        "page": 1,
        "page_size": 10,
        "total": 1,
    }


class StubPriceService:
    async def collect(
        self, limit: int, batch_size: int, country_code: str
    ) -> PriceCollectionResult:
        assert (limit, batch_size, country_code) == (10, 5, "TR")
        return PriceCollectionResult(
            processed=10, updated=6, unchanged=2, failed=1, skipped=1
        )


def test_price_collection_endpoint() -> None:
    app.dependency_overrides[get_price_collection_service] = lambda: StubPriceService()
    try:
        response = TestClient(app).post(
            "/api/v1/games/collect/prices?limit=10&batch_size=5&country_code=tr"
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {
        "processed": 10,
        "updated": 6,
        "unchanged": 2,
        "failed": 1,
        "skipped": 1,
    }


def test_price_history_endpoint() -> None:
    game_id = uuid4()
    row = GamePriceHistory(
        id=uuid4(),
        game_id=game_id,
        current_price=499,
        original_price=999,
        discount_percent=50,
        currency="USD",
        is_free=False,
        collected_at=datetime(2026, 7, 30, tzinfo=UTC),
    )
    session = AsyncMock(spec=AsyncSession)
    session.scalar.side_effect = [game_id, 1]
    scalars = Mock()
    scalars.all.return_value = [row]
    session.scalars.return_value = scalars

    async def override_session() -> AsyncGenerator[AsyncMock, None]:
        yield session

    app.dependency_overrides[get_db_session] = override_session
    try:
        response = TestClient(app).get(
            f"/api/v1/games/{game_id}/price-history?page=1&page_size=10&order=asc"
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {
        "game_id": str(game_id),
        "items": [
            {
                "id": str(row.id),
                "current_price": 499,
                "original_price": 999,
                "discount_percent": 50,
                "currency": "USD",
                "is_free": False,
                "collected_at": "2026-07-30T00:00:00Z",
            }
        ],
        "page": 1,
        "page_size": 10,
        "total": 1,
        "order": "asc",
    }


class StubPlayerService:
    async def collect(
        self, limit: int, batch_size: int, offset: int, force: bool, min_interval_minutes: int
    ) -> PlayerCountCollectionResult:
        assert (limit, batch_size, offset, force, min_interval_minutes) == (10, 5, 20, True, 15)
        return PlayerCountCollectionResult(
            processed=10, saved=8, skipped=1, failed=1, zero_player_games=2
        )


def test_player_count_collection_endpoint() -> None:
    app.dependency_overrides[get_player_count_collection_service] = lambda: StubPlayerService()
    try:
        response = TestClient(app).post(
            "/api/v1/games/collect/player-counts?limit=10&batch_size=5&offset=20&force=true"
        )
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json() == {
        "processed": 10,
        "saved": 8,
        "skipped": 1,
        "failed": 1,
        "zero_player_games": 2,
    }


def test_player_history_endpoint_with_date_range() -> None:
    game_id = uuid4()
    row = GamePlayerHistory(
        id=uuid4(), game_id=game_id, player_count=321,
        collected_at=datetime(2026, 7, 30, tzinfo=UTC),
    )
    session = AsyncMock(spec=AsyncSession)
    session.scalar.side_effect = [game_id, 1]
    scalars = Mock()
    scalars.all.return_value = [row]
    session.scalars.return_value = scalars

    async def override_session() -> AsyncGenerator[AsyncMock, None]:
        yield session

    app.dependency_overrides[get_db_session] = override_session
    try:
        response = TestClient(app).get(
            f"/api/v1/games/{game_id}/player-history?page=1&page_size=10&order=desc"
            "&from=2026-07-29T00:00:00Z&to=2026-07-31T00:00:00Z"
        )
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json()["items"][0]["player_count"] == 321
    assert response.json()["order"] == "desc"
