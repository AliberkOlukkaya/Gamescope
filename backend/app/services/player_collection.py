import logging
from datetime import UTC, datetime, timedelta

from app.core.exceptions import ApplicationError
from app.integrations.steam_player import SteamPlayerCountClient
from app.repositories.player import PlayerRepository
from app.schemas.player import PlayerCountCollectionResult

logger = logging.getLogger(__name__)


class SteamPlayerCountCollectionService:
    def __init__(
        self, client: SteamPlayerCountClient, repository: PlayerRepository
    ) -> None:
        self._client = client
        self._repository = repository

    async def collect(
        self,
        limit: int,
        batch_size: int,
        offset: int,
        force: bool,
        min_interval_minutes: int,
    ) -> PlayerCountCollectionResult:
        games = await self._repository.get_steam_games(limit, offset)
        counts = {
            "processed": 0,
            "saved": 0,
            "skipped": 0,
            "failed": 0,
            "zero_player_games": 0,
        }
        cutoff = datetime.now(UTC) - timedelta(minutes=min_interval_minutes)
        try:
            for batch_offset in range(0, len(games), batch_size):
                for game in games[batch_offset : batch_offset + batch_size]:
                    counts["processed"] += 1
                    try:
                        if not game.external_id.isdecimal() or int(game.external_id) <= 0:
                            counts["skipped"] += 1
                            logger.warning(
                                "Skipping invalid Steam appid for game_id=%s", game.id
                            )
                            continue
                        if (
                            not force
                            and game.player_count_updated_at is not None
                            and game.player_count_updated_at >= cutoff
                        ):
                            counts["skipped"] += 1
                            continue
                        player_count = await self._client.fetch_player_count(
                            int(game.external_id)
                        )
                        if player_count is None:
                            counts["skipped"] += 1
                            continue
                        if player_count == 0:
                            counts["zero_player_games"] += 1
                        saved = await self._repository.save_measurement(
                            game.id,
                            player_count,
                            force,
                            min_interval_minutes,
                        )
                        counts["saved" if saved else "skipped"] += 1
                    except ApplicationError as exc:
                        counts["failed"] += 1
                        logger.error(
                            "Steam player-count collection failed for game_id=%s appid=%s: %s",
                            game.id,
                            game.external_id,
                            exc.message,
                        )
                    except Exception as exc:
                        counts["failed"] += 1
                        logger.exception(
                            "Unexpected player-count failure for game_id=%s appid=%s: %s",
                            game.id,
                            game.external_id,
                            type(exc).__name__,
                        )
        finally:
            await self._client.aclose()
        return PlayerCountCollectionResult(**counts)
