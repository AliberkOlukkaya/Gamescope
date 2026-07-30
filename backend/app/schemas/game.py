from pydantic import BaseModel, ConfigDict, Field


class NormalizedGame(BaseModel):
    """Canonical game representation shared by every source integration."""

    model_config = ConfigDict(frozen=True)

    source: str = Field(min_length=1, max_length=32)
    external_id: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=512)


class GameSyncResult(BaseModel):
    source: str
    received: int
    normalized: int
    saved: int
