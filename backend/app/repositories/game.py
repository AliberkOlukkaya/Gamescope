from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import and_, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.game import Game
from app.models.price import GamePriceHistory
from app.models.rawg import GameRawgMatch, RawgGame
from app.schemas.game import NormalizedGame
from app.schemas.rawg import (
    EnrichmentGame,
    GameDetailResponse,
    GameListItem,
    LatestPriceResponse,
    RawgMatchDecision,
    RawgMetadataResponse,
)
from app.integrations.rawg import RawgGameDetail


class GameRepository:
    def __init__(self, session: AsyncSession, batch_size: int = 1000) -> None:
        self._session = session
        self._batch_size = batch_size

    async def upsert_many(self, games: Sequence[NormalizedGame]) -> int:
        """Insert games and refresh names for already-known source identities."""
        try:
            for offset in range(0, len(games), self._batch_size):
                batch = games[offset : offset + self._batch_size]
                values = [game.model_dump() for game in batch]
                statement = insert(Game).values(values)
                statement = statement.on_conflict_do_update(
                    constraint="uq_games_source_external_id",
                    set_={"name": statement.excluded.name, "updated_at": func.now()},
                )
                await self._session.execute(statement)
            await self._session.commit()
        except Exception:
            await self._session.rollback()
            raise
        return len(games)

    async def get_unenriched_steam_games(self, limit: int) -> list[EnrichmentGame]:
        statement = (
            select(Game)
            .outerjoin(GameRawgMatch, GameRawgMatch.game_id == Game.id)
            .where(Game.source == "steam", GameRawgMatch.id.is_(None))
            .order_by(Game.created_at, Game.id)
            .limit(limit)
        )
        games = (await self._session.scalars(statement)).all()
        return [EnrichmentGame(id=game.id, name=game.name) for game in games]

    async def save_rawg_decision(
        self,
        game_id: UUID,
        decision: RawgMatchDecision,
        detail: RawgGameDetail | None = None,
    ) -> bool:
        """Persist one review decision; return whether metadata was linked."""
        try:
            if decision.status != "matched" or detail is None:
                self._session.add(
                    GameRawgMatch(
                        game_id=game_id,
                        status=decision.status,
                        confidence=decision.confidence,
                        candidate_rawg_id=decision.candidate_rawg_id,
                    )
                )
                await self._session.commit()
                return False

            duplicate_link = await self._session.scalar(
                select(GameRawgMatch).where(GameRawgMatch.rawg_id == detail.id)
            )
            if duplicate_link is not None and duplicate_link.game_id != game_id:
                self._session.add(
                    GameRawgMatch(
                        game_id=game_id,
                        status="review_needed",
                        confidence=decision.confidence,
                        candidate_rawg_id=detail.id,
                    )
                )
                await self._session.commit()
                return False

            values = self._rawg_values(detail)
            statement = insert(RawgGame).values(values)
            statement = statement.on_conflict_do_update(
                index_elements=[RawgGame.rawg_id],
                set_={**values, "updated_at": func.now()},
            )
            await self._session.execute(statement)
            self._session.add(
                GameRawgMatch(
                    game_id=game_id,
                    rawg_id=detail.id,
                    candidate_rawg_id=detail.id,
                    status="matched",
                    confidence=decision.confidence,
                )
            )
            await self._session.commit()
            return True
        except Exception:
            await self._session.rollback()
            raise

    async def save_rawg_failure(self, game_id: UUID, reason: str) -> None:
        self._session.add(
            GameRawgMatch(game_id=game_id, status="failed", failure_reason=reason[:512])
        )
        await self._session.commit()

    async def list_games(
        self,
        page: int,
        page_size: int,
        search: str | None,
        source: str | None,
        genre: str | None = None,
        platform: str | None = None,
        min_price: int | None = None,
        max_price: int | None = None,
        free_only: bool = False,
        discounted_only: bool = False,
        min_rating: float | None = None,
        released_year: int | None = None,
        sort: str = "name_asc",
        include_total: bool = True,
    ) -> tuple[list[GameListItem], int]:
        latest_price_ids = (
            select(GamePriceHistory.id)
            .distinct(GamePriceHistory.game_id)
            .order_by(
                GamePriceHistory.game_id,
                GamePriceHistory.collected_at.desc(),
                GamePriceHistory.id.desc(),
            )
            .subquery()
        )
        filters = []
        if search:
            filters.append(Game.name.ilike(f"%{search.strip()}%"))
        if source:
            filters.append(Game.source == source)
        if genre:
            filters.append(RawgGame.genres.contains([{"name": genre}]))
        if platform:
            filters.append(RawgGame.platforms.contains([{"name": platform}]))
        if min_price is not None:
            filters.append(GamePriceHistory.current_price >= min_price)
        if max_price is not None:
            filters.append(GamePriceHistory.current_price <= max_price)
        if free_only:
            filters.append(GamePriceHistory.is_free.is_(True))
        if discounted_only:
            filters.append(GamePriceHistory.discount_percent > 0)
        if min_rating is not None:
            filters.append(RawgGame.rating >= min_rating)
        if released_year is not None:
            filters.append(func.extract("year", RawgGame.released) == released_year)

        joins = (
            Game.__table__.outerjoin(GameRawgMatch, GameRawgMatch.game_id == Game.id)
            .outerjoin(RawgGame, RawgGame.rawg_id == GameRawgMatch.rawg_id)
            .outerjoin(
                GamePriceHistory,
                and_(
                    GamePriceHistory.game_id == Game.id,
                    GamePriceHistory.id.in_(select(latest_price_ids.c.id)),
                ),
            )
        )
        sort_map = {
            "name_asc": (Game.name.asc(),),
            "name_desc": (Game.name.desc(),),
            "released_desc": (RawgGame.released.desc().nullslast(),),
            "released_asc": (RawgGame.released.asc().nullslast(),),
            "rating_desc": (RawgGame.rating.desc().nullslast(),),
            "metacritic_desc": (RawgGame.metacritic.desc().nullslast(),),
            "price_asc": (GamePriceHistory.current_price.asc().nullslast(),),
            "price_desc": (GamePriceHistory.current_price.desc().nullslast(),),
            "discount_desc": (GamePriceHistory.discount_percent.desc().nullslast(),),
            "popular": (Game.latest_player_count.desc().nullslast(),),
        }
        ordering = sort_map.get(sort, sort_map["name_asc"])

        total = (
            await self._session.scalar(
                select(func.count(Game.id)).select_from(joins).where(*filters)
            )
            if include_total
            else 0
        )
        statement = (
            select(Game, GameRawgMatch, RawgGame, GamePriceHistory)
            .select_from(joins)
            .where(*filters)
            .order_by(*ordering, Game.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await self._session.execute(statement)).all()
        items = [
            GameListItem(
                id=game.id,
                source=game.source,
                external_id=game.external_id,
                name=game.name,
                latest_player_count=game.latest_player_count,
                player_count_updated_at=game.player_count_updated_at,
                enrichment_status=match.status if match else None,
                confidence=match.confidence if match else None,
                rawg=RawgMetadataResponse.model_validate(
                    {column.name: getattr(rawg, column.name) for column in RawgGame.__table__.columns}
                )
                if rawg
                else None,
                price=LatestPriceResponse.model_validate(
                    {
                        column.name: getattr(price, column.name)
                        for column in GamePriceHistory.__table__.columns
                        if column.name not in {"id", "game_id"}
                    }
                )
                if price
                else None,
            )
            for game, match, rawg, price in rows
        ]
        return items, int(total or 0)

    async def get_game(self, game_id: UUID) -> GameDetailResponse | None:
        latest_price = (
            select(GamePriceHistory)
            .where(GamePriceHistory.game_id == game_id)
            .order_by(GamePriceHistory.collected_at.desc(), GamePriceHistory.id.desc())
            .limit(1)
            .subquery()
        )
        price_alias = aliased(GamePriceHistory, latest_price)
        row = (
            await self._session.execute(
                select(Game, GameRawgMatch, RawgGame, price_alias)
                .outerjoin(GameRawgMatch, GameRawgMatch.game_id == Game.id)
                .outerjoin(RawgGame, RawgGame.rawg_id == GameRawgMatch.rawg_id)
                .outerjoin(price_alias, price_alias.game_id == Game.id)
                .where(Game.id == game_id)
            )
        ).first()
        if row is None:
            return None
        game, match, rawg, latest = row
        price = LatestPriceResponse.model_validate(
            {
                column.name: getattr(latest, column.name)
                for column in GamePriceHistory.__table__.columns
                if column.name not in {"id", "game_id"}
            }
        ) if latest else None
        return GameDetailResponse(
            id=game.id,
            source=game.source,
            external_id=game.external_id,
            name=game.name,
            latest_player_count=game.latest_player_count,
            player_count_updated_at=game.player_count_updated_at,
            enrichment_status=match.status if match else None,
            confidence=match.confidence if match else None,
            rawg=RawgMetadataResponse.model_validate(
                {column.name: getattr(rawg, column.name) for column in RawgGame.__table__.columns}
            ) if rawg else None,
            price=price,
        )

    @staticmethod
    def _rawg_values(detail: RawgGameDetail) -> dict[str, object]:
        return {
            "rawg_id": detail.id,
            "slug": detail.slug,
            "name": detail.name,
            "description": detail.description,
            "background_image": detail.background_image,
            "released": detail.released,
            "genres": [item.model_dump(exclude_none=True) for item in detail.genres],
            "tags": [item.model_dump(exclude_none=True) for item in detail.tags],
            "platforms": [entry.platform.model_dump(exclude_none=True) for entry in detail.platforms],
            "developers": [item.model_dump(exclude_none=True) for item in detail.developers],
            "publishers": [item.model_dump(exclude_none=True) for item in detail.publishers],
            "rating": detail.rating,
            "metacritic": detail.metacritic,
        }
