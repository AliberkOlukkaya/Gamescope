import asyncio
from datetime import UTC, datetime
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ApplicationError
from app.integrations.steam_price import SteamPrice, SteamPriceClient, SteamStoreRateLimitError
from app.models.price import GamePriceHistory
from app.repositories.price import PriceRepository
from app.schemas.price import PriceCollectionGame
from app.services.price_collection import SteamPriceCollectionService


def run_price_client(
    handler: Mock, *, appid: int = 620, retries: int = 0
) -> SteamPrice | None:
    async def no_sleep(delay: float) -> None:
        return None

    async def run() -> SteamPrice | None:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        ) as http_client:
            client = SteamPriceClient(
                "https://store.test",
                timeout_seconds=1,
                max_retries=retries,
                retry_delay_seconds=0,
                client=http_client,
                sleep=no_sleep,
            )
            return await client.fetch_price(appid, "TR")

    return asyncio.run(run())


def steam_response(appid: int, data: dict[str, object]) -> httpx.Response:
    return httpx.Response(200, json={str(appid): {"success": True, "data": data}})


def test_paid_game_price() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["cc"] == "TR"
        return steam_response(
            620,
            {
                "is_free": False,
                "price_overview": {
                    "currency": "USD",
                    "initial": 999,
                    "final": 999,
                    "discount_percent": 0,
                },
            },
        )

    assert run_price_client(handler) == SteamPrice(
        current_price=999,
        original_price=999,
        discount_percent=0,
        currency="USD",
        is_free=False,
    )


def test_free_game_price() -> None:
    price = run_price_client(
        lambda request: steam_response(620, {"is_free": True})
    )
    assert price == SteamPrice(
        current_price=0,
        original_price=0,
        discount_percent=0,
        currency=None,
        is_free=True,
    )


def test_discounted_game_price() -> None:
    price = run_price_client(
        lambda request: steam_response(
            620,
            {
                "price_overview": {
                    "currency": "USD",
                    "initial": 1999,
                    "final": 499,
                    "discount_percent": 75,
                }
            },
        )
    )
    assert price is not None
    assert (price.original_price, price.current_price, price.discount_percent) == (
        1999,
        499,
        75,
    )


def test_missing_price_is_skipped() -> None:
    assert run_price_client(
        lambda request: steam_response(620, {"is_free": False})
    ) is None


def test_steam_price_timeout_retries_then_fails() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("timeout", request=request)

    with pytest.raises(ApplicationError) as error:
        run_price_client(handler, retries=2)
    assert error.value.status_code == 504
    assert calls == 3


def test_steam_price_rate_limit_retries_then_fails() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(429, headers={"retry-after": "0"})

    with pytest.raises(SteamStoreRateLimitError):
        run_price_client(handler, retries=1)
    assert calls == 2


def test_unchanged_price_does_not_create_history() -> None:
    session = Mock(spec=AsyncSession)
    session.scalar = AsyncMock(
        return_value=GamePriceHistory(
            game_id=uuid4(),
            current_price=999,
            original_price=999,
            discount_percent=0,
            currency="USD",
            is_free=False,
        )
    )
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.add = Mock()

    changed = asyncio.run(
        PriceRepository(session).save_if_changed(
            uuid4(),
            SteamPrice(
                current_price=999,
                original_price=999,
                discount_percent=0,
                currency="USD",
                is_free=False,
            ),
        )
    )

    assert changed is False
    session.add.assert_not_called()
    session.commit.assert_not_awaited()


def test_changed_price_creates_new_history() -> None:
    session = Mock(spec=AsyncSession)
    session.scalar = AsyncMock(
        return_value=GamePriceHistory(
            game_id=uuid4(),
            current_price=999,
            original_price=999,
            discount_percent=0,
            currency="USD",
            is_free=False,
        )
    )
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.add = Mock()

    changed = asyncio.run(
        PriceRepository(session).save_if_changed(
            uuid4(),
            SteamPrice(
                current_price=499,
                original_price=999,
                discount_percent=50,
                currency="USD",
                is_free=False,
            ),
        )
    )

    assert changed is True
    saved = session.add.call_args.args[0]
    assert saved.current_price == 499
    assert saved.discount_percent == 50
    session.commit.assert_awaited_once()


def test_first_price_observation_always_creates_history() -> None:
    session = Mock(spec=AsyncSession)
    session.scalar = AsyncMock(return_value=None)
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.add = Mock()

    changed = asyncio.run(
        PriceRepository(session).save_if_changed(
            uuid4(),
            SteamPrice(
                current_price=0,
                original_price=0,
                discount_percent=0,
                currency=None,
                is_free=True,
            ),
        )
    )

    assert changed is True
    assert session.add.call_args.args[0].is_free is True
    session.commit.assert_awaited_once()


def test_batch_continues_after_one_game_fails() -> None:
    games = [
        PriceCollectionGame(id=uuid4(), external_id="10", name="First"),
        PriceCollectionGame(id=uuid4(), external_id="20", name="Second"),
    ]
    client = Mock()
    client.fetch_price = AsyncMock(
        side_effect=[
            ApplicationError("temporary failure", status_code=502),
            SteamPrice(
                current_price=100,
                original_price=100,
                discount_percent=0,
                currency="USD",
                is_free=False,
            ),
        ]
    )
    client.aclose = AsyncMock()
    repository = Mock()
    repository.get_steam_games = AsyncMock(return_value=games)
    repository.save_if_changed = AsyncMock(return_value=True)

    result = asyncio.run(
        SteamPriceCollectionService(client, repository).collect(2, 1, "TR")
    )

    assert result.model_dump() == {
        "processed": 2,
        "updated": 1,
        "unchanged": 0,
        "failed": 1,
        "skipped": 0,
    }
    assert client.fetch_price.await_count == 2


def test_price_history_repository_paginates_chronologically() -> None:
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
    session = Mock(spec=AsyncSession)
    session.scalar = AsyncMock(return_value=1)
    scalars = Mock()
    scalars.all.return_value = [row]
    session.scalars = AsyncMock(return_value=scalars)

    items, total = asyncio.run(
        PriceRepository(session).get_history(game_id, 1, 25, "asc")
    )

    assert total == 1
    assert items[0].current_price == 499
    assert items[0].collected_at == row.collected_at
