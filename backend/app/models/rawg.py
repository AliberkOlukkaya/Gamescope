from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RawgGame(Base):
    """De-duplicated RAWG metadata, stored once per RAWG identity."""

    __tablename__ = "rawg_games"

    rawg_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    slug: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(512), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    background_image: Mapped[str | None] = mapped_column(String(2048))
    released: Mapped[date | None] = mapped_column(Date)
    genres: Mapped[list[dict[str, object]]] = mapped_column(JSONB, default=list, nullable=False)
    tags: Mapped[list[dict[str, object]]] = mapped_column(JSONB, default=list, nullable=False)
    platforms: Mapped[list[dict[str, object]]] = mapped_column(JSONB, default=list, nullable=False)
    developers: Mapped[list[dict[str, object]]] = mapped_column(JSONB, default=list, nullable=False)
    publishers: Mapped[list[dict[str, object]]] = mapped_column(JSONB, default=list, nullable=False)
    rating: Mapped[float | None] = mapped_column(Float)
    metacritic: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class GameRawgMatch(Base):
    """Reviewable link between a source game and a RAWG candidate."""

    __tablename__ = "game_rawg_matches"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    game_id: Mapped[UUID] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    rawg_id: Mapped[int | None] = mapped_column(
        ForeignKey("rawg_games.rawg_id", ondelete="RESTRICT"), unique=True
    )
    candidate_rawg_id: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    confidence: Mapped[float | None] = mapped_column(Float)
    failure_reason: Mapped[str | None] = mapped_column(String(512))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
