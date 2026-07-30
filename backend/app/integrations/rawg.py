import logging
from datetime import date

import httpx
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError

from app.core.exceptions import ApplicationError

logger = logging.getLogger(__name__)

# RAWG requires the key in the query string. Suppress dependency access/debug logs
# so request URLs (and therefore credentials) can never be emitted by this service.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


class RawgNamedItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: int
    name: str
    slug: str | None = None


class RawgPlatformEntry(BaseModel):
    model_config = ConfigDict(extra="ignore")

    platform: RawgNamedItem


class RawgGameCandidate(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: int
    slug: str
    name: str
    released: date | None = None
    platforms: list[RawgPlatformEntry] = Field(default_factory=list)
    rating: float | None = None
    metacritic: int | None = None


class RawgGameDetail(RawgGameCandidate):
    description: str | None = None
    background_image: str | None = None
    genres: list[RawgNamedItem] = Field(default_factory=list)
    tags: list[RawgNamedItem] = Field(default_factory=list)
    developers: list[RawgNamedItem] = Field(default_factory=list)
    publishers: list[RawgNamedItem] = Field(default_factory=list)


class RawgSearchResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    results: list[RawgGameCandidate]


class RawgRateLimitError(ApplicationError):
    pass


class RawgClient:
    def __init__(
        self,
        base_url: str,
        api_key: SecretStr | None,
        timeout_seconds: float,
        search_results: int = 5,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._timeout = timeout_seconds
        self._search_results = search_results
        self._client = client

    def ensure_configured(self) -> None:
        if self._api_key is None or not self._api_key.get_secret_value().strip():
            raise ApplicationError(
                "RAWG zenginleştirmesi için RAWG_API_KEY yapılandırılmalıdır",
                status_code=503,
            )

    async def search_games(self, name: str) -> list[RawgGameCandidate]:
        payload = await self._get(
            "/games",
            {
                "search": name,
                "search_precise": "true",
                "page_size": self._search_results,
            },
        )
        try:
            return RawgSearchResponse.model_validate(payload).results
        except ValidationError as exc:
            logger.error("RAWG search validation error: %s", type(exc).__name__)
            raise ApplicationError(
                "RAWG arama cevabı beklenen yapıda değil", status_code=502
            ) from exc

    async def get_game(self, rawg_id: int) -> RawgGameDetail:
        payload = await self._get(f"/games/{rawg_id}", {})
        try:
            return RawgGameDetail.model_validate(payload)
        except ValidationError as exc:
            logger.error("RAWG detail validation error: %s", type(exc).__name__)
            raise ApplicationError(
                "RAWG oyun detayı beklenen yapıda değil", status_code=502
            ) from exc

    async def _get(self, path: str, params: dict[str, object]) -> object:
        self.ensure_configured()
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient()
        safe_params = {**params, "key": self._api_key.get_secret_value()}  # type: ignore[union-attr]
        try:
            response = await client.get(
                f"{self._base_url}{path}", params=safe_params, timeout=self._timeout
            )
        except httpx.TimeoutException as exc:
            logger.error("RAWG API timeout after %.1f seconds", self._timeout)
            raise ApplicationError(
                "RAWG API isteği zaman aşımına uğradı", status_code=504
            ) from exc
        except httpx.RequestError as exc:
            logger.error("RAWG API connection error: %s", type(exc).__name__)
            raise ApplicationError("RAWG API bağlantısı kurulamadı", status_code=502) from exc
        finally:
            if owns_client:
                await client.aclose()

        if response.status_code == 429:
            retry_after = response.headers.get("retry-after")
            logger.warning("RAWG rate limit reached; retry_after=%s", retry_after or "unknown")
            raise RawgRateLimitError(
                "RAWG API rate limiti aşıldı; daha sonra tekrar deneyin",
                status_code=503,
            )
        if response.status_code in (401, 403):
            logger.error("RAWG API authentication failed: status=%d", response.status_code)
            raise ApplicationError(
                "RAWG API anahtarı geçersiz veya yetkisiz", status_code=502
            )
        if response.is_error:
            logger.error("RAWG API HTTP error: status=%d", response.status_code)
            raise ApplicationError(
                f"RAWG API HTTP {response.status_code} hatası döndürdü",
                status_code=502,
            )
        try:
            return response.json()
        except ValueError as exc:
            logger.error("RAWG API JSON parse error")
            raise ApplicationError("RAWG API geçersiz JSON döndürdü", status_code=502) from exc
