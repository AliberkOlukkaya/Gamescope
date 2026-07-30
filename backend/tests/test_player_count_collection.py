import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ApplicationError
from app.integrations.steam_player import SteamPlayerCountClient, SteamPlayerRateLimitError
from app.models.game import Game
from app.models.player import GamePlayerHistory
from app.repositories.player import PlayerRepository
from app.schemas.player import PlayerCollectionGame
from app.services.player_collection import SteamPlayerCountCollectionService


def run_client(handler: Mock, *, appid: int = 730, retries: int = 0) -> int | None:
    async def no_sleep(delay: float) -> None:
        return None

    async def run() -> int | None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
            return await SteamPlayerCountClient(
                "https://steam.test",
                timeout_seconds=1,
                max_retries=retries,
                retry_delay_seconds=0,
                client=http_client,
                sleep=no_sleep,
            ).fetch_player_count(appid)

    return asyncio.run(run())


def test_positive_player_count() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["appid"] == "730"
        assert request.url.path.endswith("/ISteamUserStats/GetNumberOfCurrentPlayers/v1/")
        return httpx.Response(200, json={"response": {"player_count": 999, "result": 1}})

    assert run_client(handler) == 999


def test_zero_player_count_is_valid() -> None:
    assert run_client(
        lambda request: httpx.Response(200, json={"response": {"player_count": 0}})
    ) == 0


def test_invalid_appid_is_rejected_before_request() -> None:
    with pytest.raises(ApplicationError):
        run_client(Mock(), appid=0)


def test_missing_player_count_is_unsupported() -> None:
    assert run_client(lambda request: httpx.Response(200, json={"response": {}})) is None


def test_timeout_retries_then_fails() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("timeout", request=request)

    with pytest.raises(ApplicationError) as error:
        run_client(handler, retries=2)
    assert error.value.status_code == 504
    assert calls == 3


def test_rate_limit_retries_then_fails() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(429, headers={"retry-after": "0"})

    with pytest.raises(SteamPlayerRateLimitError):
        run_client(handler, retries=1)
    assert calls == 2


def test_retry_then_success() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(503)
        return httpx.Response(200, json={"response": {"player_count": 12}})

    assert run_client(handler, retries=1) == 12
    assert calls == 2


def test_server_error_retries_then_final_failure() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(503)

    with pytest.raises(ApplicationError):
        run_client(handler, retries=1)
    assert calls == 2


def make_service(games: list[PlayerCollectionGame], side_effect: list[object]):
    client = Mock()
    client.fetch_player_count = AsyncMock(side_effect=side_effect)
    client.aclose = AsyncMock()
    repository = Mock()
    repository.get_steam_games = AsyncMock(return_value=games)
    repository.save_measurement = AsyncMock(return_value=True)
    return SteamPlayerCountCollectionService(client, repository), client, repository


def test_batch_continues_after_one_failure_and_counts_zero() -> None:
    games = [
        PlayerCollectionGame(id=uuid4(), external_id="10", name="First"),
        PlayerCollectionGame(id=uuid4(), external_id="20", name="Second"),
    ]
    service, client, _ = make_service(
        games, [ApplicationError("temporary", 502), 0]
    )
    result = asyncio.run(service.collect(2, 1, 0, False, 15))
    assert result.model_dump() == {
        "processed": 2,
        "saved": 1,
        "skipped": 0,
        "failed": 1,
        "zero_player_games": 1,
    }
    assert client.fetch_player_count.await_count == 2


def test_minimum_interval_skips_without_calling_steam() -> None:
    game = PlayerCollectionGame(
        id=uuid4(),
        external_id="730",
        name="Recent",
        player_count_updated_at=datetime.now(UTC) - timedelta(minutes=1),
    )
    service, client, _ = make_service([game], [])
    result = asyncio.run(service.collect(1, 1, 0, False, 15))
    assert (result.skipped, result.saved) == (1, 0)
    client.fetch_player_count.assert_not_awaited()


def test_force_bypasses_minimum_interval() -> None:
    game = PlayerCollectionGame(
        id=uuid4(),
        external_id="730",
        name="Recent",
        player_count_updated_at=datetime.now(UTC),
    )
    service, client, repository = make_service([game], [100])
    result = asyncio.run(service.collect(1, 1, 0, True, 15))
    assert result.saved == 1
    repository.save_measurement.assert_awaited_once_with(game.id, 100, True, 15)


def test_invalid_external_id_is_skipped() -> None:
    game = PlayerCollectionGame(id=uuid4(), external_id="invalid", name="Bad")
    service, client, _ = make_service([game], [])
    result = asyncio.run(service.collect(1, 1, 0, False, 15))
    assert result.skipped == 1
    client.fetch_player_count.assert_not_awaited()


def test_first_measurement_updates_latest_and_creates_history() -> None:
    game = Game(
        id=uuid4(), source="steam", external_id="730", name="CS2",
        player_count_updated_at=None,
    )
    session = Mock(spec=AsyncSession)
    session.scalar = AsyncMock(return_value=game)
    session.add = Mock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    measured_at = datetime(2026, 7, 30, tzinfo=UTC)

    saved = asyncio.run(
        PlayerRepository(session).save_measurement(
            game.id, 123, False, 15, collected_at=measured_at
        )
    )
    assert saved is True
    assert game.latest_player_count == 123
    assert game.player_count_updated_at == measured_at
    history = session.add.call_args.args[0]
    assert isinstance(history, GamePlayerHistory)
    assert history.player_count == 123


def test_repository_recheck_prevents_recent_duplicate() -> None:
    now = datetime(2026, 7, 30, tzinfo=UTC)
    game = Game(
        id=uuid4(), source="steam", external_id="730", name="CS2",
        player_count_updated_at=now - timedelta(minutes=1),
    )
    session = Mock(spec=AsyncSession)
    session.scalar = AsyncMock(return_value=game)
    session.add = Mock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    saved = asyncio.run(
        PlayerRepository(session).save_measurement(
            game.id, 123, False, 15, collected_at=now
        )
    )
    assert saved is False
    session.add.assert_not_called()


def test_player_history_pagination_and_date_filters() -> None:
    game_id = uuid4()
    row = GamePlayerHistory(
        id=uuid4(), game_id=game_id, player_count=5,
        collected_at=datetime(2026, 7, 30, tzinfo=UTC),
    )
    session = Mock(spec=AsyncSession)
    session.scalar = AsyncMock(return_value=1)
    scalars = Mock()
    scalars.all.return_value = [row]
    session.scalars = AsyncMock(return_value=scalars)
    from_at = datetime(2026, 7, 29, tzinfo=UTC)
    to_at = datetime(2026, 7, 31, tzinfo=UTC)

    items, total = asyncio.run(
        PlayerRepository(session).get_history(
            game_id, 2, 10, from_at, to_at, "desc"
        )
    )
    assert total == 1
    assert items[0].player_count == 5
    statement = session.scalars.await_args.args[0]
    assert "OFFSET" in str(statement)
    assert len(statement._where_criteria) == 3
