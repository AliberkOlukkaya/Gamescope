from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class EnrichmentGame(BaseModel):
    id: UUID
    name: str
    released: date | None = None
    platforms: list[str] = Field(default_factory=lambda: ["PC"])


class RawgMatchDecision(BaseModel):
    status: str
    confidence: float | None = None
    candidate_rawg_id: int | None = None


class RawgEnrichmentResult(BaseModel):
    processed: int
    matched: int
    unmatched: int
    review_needed: int
    updated: int
    failed: int


class RawgMetadataResponse(BaseModel):
    rawg_id: int
    slug: str
    name: str
    description: str | None
    background_image: str | None
    released: date | None
    genres: list[dict[str, object]]
    tags: list[dict[str, object]]
    platforms: list[dict[str, object]]
    developers: list[dict[str, object]]
    publishers: list[dict[str, object]]
    rating: float | None
    metacritic: int | None


class LatestPriceResponse(BaseModel):
    current_price: int | None
    original_price: int | None
    discount_percent: int
    currency: str | None
    is_free: bool
    collected_at: datetime


class GameListItem(BaseModel):
    id: UUID
    source: str
    external_id: str
    name: str
    latest_player_count: int | None = None
    player_count_updated_at: datetime | None = None
    enrichment_status: str | None
    confidence: float | None
    rawg: RawgMetadataResponse | None
    price: LatestPriceResponse | None = None


class GameDetailResponse(GameListItem):
    pass


class GameListResponse(BaseModel):
    items: list[GameListItem]
    page: int
    page_size: int
    total: int
