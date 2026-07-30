from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import ApplicationError
from app.db.session import get_db_session
from app.integrations.steam import SteamClient
from app.integrations.steam_price import SteamPriceClient
from app.integrations.steam_player import SteamPlayerCountClient
from app.integrations.rawg import RawgClient
from app.repositories.game import GameRepository
from app.repositories.price import PriceRepository
from app.repositories.player import PlayerRepository
from app.schemas.game import GameSyncResult
from app.schemas.rawg import GameDetailResponse, GameListResponse, RawgEnrichmentResult
from app.schemas.price import PriceCollectionResult, PriceHistoryResponse
from app.schemas.player import PlayerCountCollectionResult, PlayerHistoryResponse
from app.services.game_sync import SteamGameSyncService
from app.services.rawg_enrichment import RawgEnrichmentService
from app.services.price_collection import SteamPriceCollectionService
from app.services.player_collection import SteamPlayerCountCollectionService

router = APIRouter(prefix="/games", tags=["games"])


def get_steam_sync_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SteamGameSyncService:
    settings = get_settings()
    return SteamGameSyncService(
        client=SteamClient(
            base_url=settings.steam_api_base_url,
            api_key=settings.steam_api_key,
            timeout_seconds=settings.steam_api_timeout_seconds,
            max_results=settings.steam_api_max_results,
            max_pages=settings.steam_api_max_pages,
        ),
        repository=GameRepository(session, batch_size=settings.steam_sync_batch_size),
    )


def get_rawg_enrichment_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> RawgEnrichmentService:
    settings = get_settings()
    return RawgEnrichmentService(
        client=RawgClient(
            base_url=settings.rawg_api_base_url,
            api_key=settings.rawg_api_key,
            timeout_seconds=settings.rawg_api_timeout_seconds,
            search_results=settings.rawg_search_results,
        ),
        repository=GameRepository(session),
    )


def get_price_collection_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SteamPriceCollectionService:
    settings = get_settings()
    return SteamPriceCollectionService(
        client=SteamPriceClient(
            base_url=settings.steam_store_base_url,
            timeout_seconds=settings.steam_price_timeout_seconds,
            max_retries=settings.steam_price_max_retries,
            retry_delay_seconds=settings.steam_price_retry_delay_seconds,
        ),
        repository=PriceRepository(session),
    )


def get_player_count_collection_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SteamPlayerCountCollectionService:
    settings = get_settings()
    return SteamPlayerCountCollectionService(
        client=SteamPlayerCountClient(
            base_url=settings.steam_player_count_base_url,
            timeout_seconds=settings.steam_player_timeout_seconds,
            max_retries=settings.steam_player_max_retries,
            retry_delay_seconds=settings.steam_player_retry_delay_seconds,
        ),
        repository=PlayerRepository(session),
    )


@router.post(
    "/sync/steam",
    response_model=GameSyncResult,
    status_code=status.HTTP_200_OK,
    summary="Fetch and persist the Steam game catalogue",
)
async def sync_steam_games(
    service: Annotated[SteamGameSyncService, Depends(get_steam_sync_service)],
) -> GameSyncResult:
    return await service.sync()


@router.post(
    "/enrich/rawg",
    response_model=RawgEnrichmentResult,
    summary="Enrich a small batch of Steam games with RAWG metadata",
)
async def enrich_games_with_rawg(
    service: Annotated[RawgEnrichmentService, Depends(get_rawg_enrichment_service)],
    batch_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> RawgEnrichmentResult:
    return await service.enrich(batch_size)


@router.post(
    "/collect/prices",
    response_model=PriceCollectionResult,
    summary="Collect current Steam prices into timestamped history",
)
async def collect_steam_prices(
    service: Annotated[SteamPriceCollectionService, Depends(get_price_collection_service)],
    limit: Annotated[int, Query(ge=1, le=1000)] = 25,
    batch_size: Annotated[int, Query(ge=1, le=100)] = 10,
    country_code: Annotated[str | None, Query(min_length=2, max_length=2)] = None,
) -> PriceCollectionResult:
    settings = get_settings()
    effective_country = (country_code or settings.steam_country_code).strip().upper()
    if not effective_country.isalpha() or len(effective_country) != 2:
        raise ApplicationError("country_code iki harfli bir ülke kodu olmalıdır")
    return await service.collect(limit, batch_size, effective_country)


@router.post(
    "/collect/player-counts",
    response_model=PlayerCountCollectionResult,
    summary="Collect current Steam player counts into timestamped history",
)
async def collect_steam_player_counts(
    service: Annotated[
        SteamPlayerCountCollectionService, Depends(get_player_count_collection_service)
    ],
    limit: Annotated[int, Query(ge=1, le=1000)] = 25,
    batch_size: Annotated[int, Query(ge=1, le=100)] = 10,
    offset: Annotated[int, Query(ge=0)] = 0,
    force: bool = False,
) -> PlayerCountCollectionResult:
    settings = get_settings()
    return await service.collect(
        limit, batch_size, offset, force, settings.player_count_min_interval_minutes
    )


@router.get(
    "/{game_id}/price-history",
    response_model=PriceHistoryResponse,
    summary="Get chronological price history for one game",
)
async def get_price_history(
    game_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    order: Literal["asc", "desc"] = "asc",
) -> PriceHistoryResponse:
    repository = PriceRepository(session)
    if not await repository.game_exists(game_id):
        raise ApplicationError("Oyun bulunamadı", status_code=404)
    items, total = await repository.get_history(game_id, page, page_size, order)
    return PriceHistoryResponse(
        game_id=game_id,
        items=items,
        page=page,
        page_size=page_size,
        total=total,
        order=order,
    )


@router.get(
    "/{game_id}/player-history",
    response_model=PlayerHistoryResponse,
    summary="Get timestamped Steam player-count history for one game",
)
async def get_player_history(
    game_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    from_at: Annotated[datetime | None, Query(alias="from")] = None,
    to_at: Annotated[datetime | None, Query(alias="to")] = None,
    order: Literal["asc", "desc"] = "asc",
) -> PlayerHistoryResponse:
    if from_at is not None and to_at is not None and from_at > to_at:
        raise ApplicationError("from değeri to değerinden sonra olamaz")
    repository = PlayerRepository(session)
    if not await repository.game_exists(game_id):
        raise ApplicationError("Oyun bulunamadı", status_code=404)
    items, total = await repository.get_history(
        game_id, page, page_size, from_at, to_at, order
    )
    return PlayerHistoryResponse(
        game_id=game_id,
        items=items,
        page=page,
        page_size=page_size,
        total=total,
        order=order,
    )


@router.get("", response_model=GameListResponse, summary="List stored games")
async def list_games(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    search: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
    source: Annotated[str | None, Query(min_length=1, max_length=32)] = None,
    genre: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
    platform: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
    min_price: Annotated[int | None, Query(ge=0)] = None,
    max_price: Annotated[int | None, Query(ge=0)] = None,
    free_only: bool = False,
    discounted_only: bool = False,
    min_rating: Annotated[float | None, Query(ge=0, le=5)] = None,
    released_year: Annotated[int | None, Query(ge=1950, le=2100)] = None,
    sort: Annotated[str, Query(pattern="^(name_(asc|desc)|released_(asc|desc)|rating_desc|metacritic_desc|price_(asc|desc)|discount_desc|popular)$")] = "name_asc",
    include_total: bool = True,
) -> GameListResponse:
    if min_price is not None and max_price is not None and min_price > max_price:
        raise ApplicationError("min_price max_price değerinden büyük olamaz")
    items, total = await GameRepository(session).list_games(
        page=page,
        page_size=page_size,
        search=search,
        source=source,
        genre=genre,
        platform=platform,
        min_price=min_price,
        max_price=max_price,
        free_only=free_only,
        discounted_only=discounted_only,
        min_rating=min_rating,
        released_year=released_year,
        sort=sort,
        include_total=include_total,
    )
    return GameListResponse(items=items, page=page, page_size=page_size, total=total)


@router.get("/{game_id}", response_model=GameDetailResponse, summary="Get one stored game")
async def get_game_detail(
    game_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> GameDetailResponse:
    game = await GameRepository(session).get_game(game_id)
    if game is None:
        raise ApplicationError("Oyun bulunamadı", status_code=404)
    return game
