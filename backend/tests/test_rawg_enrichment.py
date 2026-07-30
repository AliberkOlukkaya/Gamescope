import asyncio
from datetime import date
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr

from app.core.exceptions import ApplicationError
from app.integrations.rawg import (
    RawgClient,
    RawgGameCandidate,
    RawgGameDetail,
    RawgNamedItem,
    RawgPlatformEntry,
    RawgRateLimitError,
)
from app.schemas.rawg import EnrichmentGame
from app.services.rawg_enrichment import RawgEnrichmentService


def candidate(rawg_id: int, name: str, platform: str = "PC") -> RawgGameCandidate:
    return RawgGameCandidate(
        id=rawg_id,
        slug=name.casefold().replace(" ", "-"),
        name=name,
        released=date(2020, 1, 1),
        platforms=[
            RawgPlatformEntry(
                platform=RawgNamedItem(id=4, name=platform, slug=platform.casefold())
            )
        ],
    )


def detail(rawg_id: int, name: str) -> RawgGameDetail:
    base = candidate(rawg_id, name)
    return RawgGameDetail(
        **base.model_dump(),
        description="Description",
        genres=[RawgNamedItem(id=1, name="Action", slug="action")],
        tags=[],
        developers=[],
        publishers=[],
    )


def test_successful_match_uses_name_and_platform() -> None:
    game = EnrichmentGame(id=uuid4(), name="Portal 2", platforms=["PC"])

    decision = RawgEnrichmentService.choose_match(
        game,
        [candidate(1, "Portal 2"), candidate(2, "Portal 2 Soundtrack", "PlayStation")],
    )

    assert decision.status == "matched"
    assert decision.candidate_rawg_id == 1
    assert decision.confidence == 1.0


def test_no_match_is_unmatched() -> None:
    game = EnrichmentGame(id=uuid4(), name="Unknown Game")
    assert RawgEnrichmentService.choose_match(game, []).status == "unmatched"


def test_ambiguous_equal_candidates_require_review() -> None:
    game = EnrichmentGame(id=uuid4(), name="Doom")
    decision = RawgEnrichmentService.choose_match(
        game, [candidate(1, "Doom"), candidate(2, "Doom")]
    )
    assert decision.status == "review_needed"
    assert decision.confidence == 1.0


def test_rawg_client_rejects_missing_api_key() -> None:
    client = RawgClient("https://rawg.test/api", None, 1)
    with pytest.raises(ApplicationError) as error:
        client.ensure_configured()
    assert error.value.status_code == 503
    assert "RAWG_API_KEY" in error.value.message


def test_rawg_client_reports_timeout() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timeout", request=request)

    async def run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
            client = RawgClient(
                "https://rawg.test/api", SecretStr("secret"), 1, client=http_client
            )
            await client.search_games("Portal")

    with pytest.raises(ApplicationError) as error:
        asyncio.run(run())
    assert error.value.status_code == 504


def test_rawg_client_reports_rate_limit() -> None:
    async def run() -> None:
        transport = httpx.MockTransport(
            lambda request: httpx.Response(429, headers={"retry-after": "60"})
        )
        async with httpx.AsyncClient(transport=transport) as http_client:
            client = RawgClient(
                "https://rawg.test/api", SecretStr("secret"), 1, client=http_client
            )
            await client.search_games("Portal")

    with pytest.raises(RawgRateLimitError) as error:
        asyncio.run(run())
    assert error.value.status_code == 503


def test_duplicate_rawg_record_becomes_review_needed() -> None:
    game = EnrichmentGame(id=uuid4(), name="Portal 2")
    client = Mock()
    client.ensure_configured = Mock()
    client.search_games = AsyncMock(return_value=[candidate(1, "Portal 2")])
    client.get_game = AsyncMock(return_value=detail(1, "Portal 2"))
    repository = Mock()
    repository.get_unenriched_steam_games = AsyncMock(return_value=[game])
    repository.save_rawg_decision = AsyncMock(return_value=False)

    result = asyncio.run(RawgEnrichmentService(client, repository).enrich(25))

    assert result.matched == 0
    assert result.review_needed == 1
    assert result.updated == 0


def test_batch_enrichment_counts_all_outcomes() -> None:
    games = [
        EnrichmentGame(id=uuid4(), name="Portal 2"),
        EnrichmentGame(id=uuid4(), name="Missing"),
    ]
    client = Mock()
    client.ensure_configured = Mock()
    client.search_games = AsyncMock(
        side_effect=[[candidate(1, "Portal 2")], []]
    )
    client.get_game = AsyncMock(return_value=detail(1, "Portal 2"))
    repository = Mock()
    repository.get_unenriched_steam_games = AsyncMock(return_value=games)
    repository.save_rawg_decision = AsyncMock(side_effect=[True, False])

    result = asyncio.run(RawgEnrichmentService(client, repository).enrich(2))

    assert result.model_dump() == {
        "processed": 2,
        "matched": 1,
        "unmatched": 1,
        "review_needed": 0,
        "updated": 1,
        "failed": 0,
    }
    repository.get_unenriched_steam_games.assert_awaited_once_with(2)
