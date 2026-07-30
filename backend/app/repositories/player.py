from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import Integer, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.game import Game
from app.models.player import GamePlayerHistory
from app.schemas.player import PlayerCollectionGame, PlayerHistoryItem


class PlayerRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_steam_games(self, limit: int, offset: int) -> list[PlayerCollectionGame]:
        statement = (
            select(Game)
            .where(
                Game.source == "steam",
                Game.external_id.op("~")(r"^[0-9]+$"),
                cast(Game.external_id, Integer) > 0,
            )
            .order_by(cast(Game.external_id, Integer), Game.id)
            .offset(offset)
            .limit(limit)
        )
        games = (await self._session.scalars(statement)).all()
        return [
            PlayerCollectionGame(
                id=game.id,
                external_id=game.external_id,
                name=game.name,
                player_count_updated_at=game.player_count_updated_at,
            )
            for game in games
        ]

    async def save_measurement(
        self,
        game_id: UUID,
        player_count: int,
        force: bool,
        min_interval_minutes: int,
        collected_at: datetime | None = None,
    ) -> bool:
        now = collected_at or datetime.now(UTC)
        try:
            game = await self._session.scalar(
                select(Game).where(Game.id == game_id).with_for_update()
            )
            if game is None:
                return False
            cutoff = now - timedelta(minutes=min_interval_minutes)
            if (
                not force
                and game.player_count_updated_at is not None
                and game.player_count_updated_at >= cutoff
            ):
                return False
            game.latest_player_count = player_count
            game.player_count_updated_at = now
            self._session.add(
                GamePlayerHistory(
                    game_id=game_id, player_count=player_count, collected_at=now
                )
            )
            await self._session.commit()
            return True
        except Exception:
            await self._session.rollback()
            raise

    async def game_exists(self, game_id: UUID) -> bool:
        return bool(await self._session.scalar(select(Game.id).where(Game.id == game_id)))

    async def get_history(
        self,
        game_id: UUID,
        page: int,
        page_size: int,
        from_at: datetime | None,
        to_at: datetime | None,
        order: Literal["asc", "desc"],
    ) -> tuple[list[PlayerHistoryItem], int]:
        filters = [GamePlayerHistory.game_id == game_id]
        if from_at is not None:
            filters.append(GamePlayerHistory.collected_at >= from_at)
        if to_at is not None:
            filters.append(GamePlayerHistory.collected_at <= to_at)
        total = await self._session.scalar(
            select(func.count(GamePlayerHistory.id)).where(*filters)
        )
        ordering = (
            GamePlayerHistory.collected_at.asc()
            if order == "asc"
            else GamePlayerHistory.collected_at.desc()
        )
        rows = (
            await self._session.scalars(
                select(GamePlayerHistory)
                .where(*filters)
                .order_by(ordering, GamePlayerHistory.id)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).all()
        return [
            PlayerHistoryItem(
                id=row.id, player_count=row.player_count, collected_at=row.collected_at
            )
            for row in rows
        ], int(total or 0)
