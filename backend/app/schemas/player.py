from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class PlayerCollectionGame(BaseModel):
    id: UUID
    external_id: str
    name: str
    player_count_updated_at: datetime | None = None


class PlayerCountCollectionResult(BaseModel):
    processed: int
    saved: int
    skipped: int
    failed: int
    zero_player_games: int


class PlayerHistoryItem(BaseModel):
    id: UUID
    player_count: int
    collected_at: datetime


class PlayerHistoryResponse(BaseModel):
    game_id: UUID
    items: list[PlayerHistoryItem]
    page: int
    page_size: int
    total: int
    order: Literal["asc", "desc"]
