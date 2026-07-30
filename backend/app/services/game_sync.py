from app.integrations.steam import SteamApp, SteamClient
from app.repositories.game import GameRepository
from app.schemas.game import GameSyncResult, NormalizedGame


class SteamGameSyncService:
    def __init__(self, client: SteamClient, repository: GameRepository) -> None:
        self._client = client
        self._repository = repository

    @staticmethod
    def normalize(apps: list[SteamApp]) -> list[NormalizedGame]:
        """Clean and de-duplicate Steam records into the canonical contract."""
        normalized: dict[str, NormalizedGame] = {}
        for app in apps:
            name = " ".join(app.name.split())
            if app.appid <= 0 or not name:
                continue
            external_id = str(app.appid)
            normalized[external_id] = NormalizedGame(
                source="steam", external_id=external_id, name=name
            )
        return list(normalized.values())

    async def sync(self) -> GameSyncResult:
        apps = await self._client.fetch_apps()
        games = self.normalize(apps)
        saved = await self._repository.upsert_many(games)
        return GameSyncResult(
            source="steam", received=len(apps), normalized=len(games), saved=saved
        )
