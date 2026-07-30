import json
import logging
from typing import Any

import httpx
from pydantic import BaseModel, ConfigDict, SecretStr, ValidationError

from app.core.exceptions import ApplicationError

logger = logging.getLogger(__name__)


class SteamApp(BaseModel):
    model_config = ConfigDict(extra="ignore")

    appid: int
    name: str


class SteamAppPage(BaseModel):
    model_config = ConfigDict(extra="ignore")

    apps: list[SteamApp]
    have_more_results: bool = False
    last_appid: int = 0


class SteamClient:
    """Async client for Steam's paginated store game catalogue."""

    def __init__(
        self,
        base_url: str,
        api_key: SecretStr | None,
        timeout_seconds: float,
        max_results: int = 50000,
        max_pages: int = 100,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._timeout = timeout_seconds
        self._max_results = max_results
        self._max_pages = max_pages
        self._client = client

    async def fetch_apps(self) -> list[SteamApp]:
        if self._api_key is None or not self._api_key.get_secret_value().strip():
            logger.error("Steam configuration error: STEAM_API_KEY is missing")
            raise ApplicationError(
                "Steam senkronizasyonu için STEAM_API_KEY yapılandırılmalıdır",
                status_code=503,
            )

        owns_client = self._client is None
        client = self._client or httpx.AsyncClient()
        apps: list[SteamApp] = []
        last_appid = 0
        seen_cursors: set[int] = set()
        try:
            for _page_number in range(1, self._max_pages + 1):
                page = await self._fetch_page(client, last_appid)
                apps.extend(page.apps)
                if not page.have_more_results:
                    logger.info("Steam bağlantısı başarılı. Toplam oyun: %d", len(apps))
                    if apps:
                        first_games = "\n".join(
                            f"{index}. {app.name}"
                            for index, app in enumerate(apps[:5], start=1)
                        )
                        logger.info("İlk oyunlar:\n%s", first_games)
                    return apps

                next_appid = page.last_appid
                if next_appid <= last_appid or next_appid in seen_cursors:
                    logger.error(
                        "Steam pagination error: cursor did not advance "
                        "(current=%d, next=%d)",
                        last_appid,
                        next_appid,
                    )
                    raise ApplicationError(
                        "Steam sayfalama anahtarı ilerlemedi; senkronizasyon durduruldu",
                        status_code=502,
                    )
                seen_cursors.add(next_appid)
                last_appid = next_appid

            logger.error("Steam pagination error: max page limit reached")
            raise ApplicationError(
                "Steam oyun listesi güvenli sayfa sınırını aştı",
                status_code=502,
            )
        finally:
            if owns_client:
                await client.aclose()

    async def _fetch_page(
        self, client: httpx.AsyncClient, last_appid: int
    ) -> SteamAppPage:
        input_data = {
            "include_games": True,
            "include_dlc": False,
            "include_software": False,
            "include_videos": False,
            "include_hardware": False,
            "last_appid": last_appid,
            "max_results": self._max_results,
        }
        try:
            response = await client.get(
                f"{self._base_url}/IStoreService/GetAppList/v1/",
                params={
                    "format": "json",
                    "input_json": json.dumps(input_data, separators=(",", ":")),
                },
                headers={
                    "accept": "application/json",
                    "x-webapi-key": self._api_key.get_secret_value(),  # type: ignore[union-attr]
                },
                timeout=self._timeout,
            )
        except httpx.TimeoutException as exc:
            logger.error("Steam API timeout after %.1f seconds", self._timeout)
            raise ApplicationError(
                "Steam API isteği zaman aşımına uğradı", status_code=504
            ) from exc
        except httpx.RequestError as exc:
            logger.error("Steam API connection error: %s", type(exc).__name__)
            raise ApplicationError(
                "Steam API bağlantısı kurulamadı", status_code=502
            ) from exc

        if response.status_code == 401:
            logger.error("Steam API returned 401 Unauthorized")
            raise ApplicationError(
                "Steam API 401 Unauthorized: API anahtarı kabul edilmedi",
                status_code=502,
            )
        if response.status_code == 403:
            logger.error("Steam API returned 403 Forbidden")
            raise ApplicationError(
                "Steam API 403 Forbidden: API anahtarının bu çağrıya yetkisi yok",
                status_code=502,
            )
        if response.status_code == 404:
            logger.error("Steam API returned 404 Not Found for IStoreService/GetAppList/v1")
            raise ApplicationError(
                "Steam API 404 Not Found: GetAppList endpoint'i bulunamadı",
                status_code=502,
            )
        if response.is_error:
            logger.error(
                "Steam API HTTP error: status=%d reason=%s",
                response.status_code,
                response.reason_phrase,
            )
            raise ApplicationError(
                f"Steam API HTTP {response.status_code} hatası döndürdü",
                status_code=502,
            )

        try:
            payload: Any = response.json()
        except ValueError as exc:
            logger.error("Steam API JSON parse error: %s", type(exc).__name__)
            raise ApplicationError(
                "Steam API geçersiz JSON döndürdü", status_code=502
            ) from exc

        if not isinstance(payload, dict):
            logger.error("Steam API validation error: root response is not an object")
            raise ApplicationError(
                "Steam API cevabı beklenen nesne yapısında değil", status_code=502
            )
        if payload.get("error"):
            logger.error("Steam API service error returned in response payload")
            raise ApplicationError("Steam API bir servis hatası döndürdü", status_code=502)

        try:
            return SteamAppPage.model_validate(payload["response"])
        except (KeyError, ValidationError) as exc:
            logger.error("Steam API validation error: %s", type(exc).__name__)
            raise ApplicationError(
                "Steam API cevabında gerekli alanlar eksik veya geçersiz",
                status_code=502,
            ) from exc
