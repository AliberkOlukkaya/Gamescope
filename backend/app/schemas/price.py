from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class PriceCollectionGame(BaseModel):
    id: UUID
    external_id: str
    name: str


class PriceCollectionResult(BaseModel):
    processed: int
    updated: int
    unchanged: int
    failed: int
    skipped: int


class PriceHistoryItem(BaseModel):
    id: UUID
    current_price: int | None
    original_price: int | None
    discount_percent: int
    currency: str | None
    is_free: bool
    collected_at: datetime


class PriceHistoryResponse(BaseModel):
    game_id: UUID
    items: list[PriceHistoryItem]
    page: int
    page_size: int
    total: int
    order: Literal["asc", "desc"]
