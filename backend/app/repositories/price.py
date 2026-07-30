from typing import Literal
from uuid import UUID

from sqlalchemy import Integer, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.steam_price import SteamPrice
from app.models.game import Game
from app.models.price import GamePriceHistory
from app.schemas.price import PriceCollectionGame, PriceHistoryItem


class PriceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_steam_games(self, limit: int) -> list[PriceCollectionGame]:
        statement = (
            select(Game)
            .where(Game.source == "steam")
            .order_by(cast(Game.external_id, Integer), Game.id)
            .limit(limit)
        )
        games = (await self._session.scalars(statement)).all()
        return [
            PriceCollectionGame(id=game.id, external_id=game.external_id, name=game.name)
            for game in games
        ]

    async def save_if_changed(self, game_id: UUID, price: SteamPrice) -> bool:
        try:
            latest = await self._session.scalar(
                select(GamePriceHistory)
                .where(GamePriceHistory.game_id == game_id)
                .order_by(GamePriceHistory.collected_at.desc(), GamePriceHistory.id.desc())
                .limit(1)
            )
            signature = (
                price.current_price,
                price.original_price,
                price.discount_percent,
                price.currency,
                price.is_free,
            )
            if latest is not None and signature == (
                latest.current_price,
                latest.original_price,
                latest.discount_percent,
                latest.currency,
                latest.is_free,
            ):
                return False

            self._session.add(
                GamePriceHistory(
                    game_id=game_id,
                    current_price=price.current_price,
                    original_price=price.original_price,
                    discount_percent=price.discount_percent,
                    currency=price.currency,
                    is_free=price.is_free,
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
        order: Literal["asc", "desc"],
    ) -> tuple[list[PriceHistoryItem], int]:
        total = await self._session.scalar(
            select(func.count(GamePriceHistory.id)).where(
                GamePriceHistory.game_id == game_id
            )
        )
        ordering = (
            GamePriceHistory.collected_at.asc()
            if order == "asc"
            else GamePriceHistory.collected_at.desc()
        )
        statement = (
            select(GamePriceHistory)
            .where(GamePriceHistory.game_id == game_id)
            .order_by(ordering, GamePriceHistory.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await self._session.scalars(statement)).all()
        return [
            PriceHistoryItem.model_validate(
                {column.name: getattr(row, column.name) for column in row.__table__.columns}
            )
            for row in rows
        ], int(total or 0)
