import logging

from app.core.exceptions import ApplicationError
from app.integrations.steam_price import SteamPriceClient
from app.repositories.price import PriceRepository
from app.schemas.price import PriceCollectionResult

logger = logging.getLogger(__name__)


class SteamPriceCollectionService:
    def __init__(self, client: SteamPriceClient, repository: PriceRepository) -> None:
        self._client = client
        self._repository = repository

    async def collect(
        self, limit: int, batch_size: int, country_code: str
    ) -> PriceCollectionResult:
        games = await self._repository.get_steam_games(limit)
        counts = {
            "processed": 0,
            "updated": 0,
            "unchanged": 0,
            "failed": 0,
            "skipped": 0,
        }
        try:
            for offset in range(0, len(games), batch_size):
                batch = games[offset : offset + batch_size]
                for game in batch:
                    counts["processed"] += 1
                    try:
                        price = await self._client.fetch_price(
                            int(game.external_id), country_code
                        )
                        if price is None:
                            counts["skipped"] += 1
                            continue
                        changed = await self._repository.save_if_changed(game.id, price)
                        counts["updated" if changed else "unchanged"] += 1
                    except ApplicationError as exc:
                        counts["failed"] += 1
                        logger.error(
                            "Steam price collection failed for game_id=%s appid=%s: %s",
                            game.id,
                            game.external_id,
                            exc.message,
                        )
                    except Exception as exc:
                        counts["failed"] += 1
                        logger.exception(
                            "Unexpected Steam price failure for game_id=%s appid=%s: %s",
                            game.id,
                            game.external_id,
                            type(exc).__name__,
                        )
        finally:
            await self._client.aclose()
        return PriceCollectionResult(**counts)
