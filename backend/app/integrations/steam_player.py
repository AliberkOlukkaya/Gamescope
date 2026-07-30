import asyncio
import logging
from collections.abc import Awaitable, Callable

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.exceptions import ApplicationError

logger = logging.getLogger(__name__)


class SteamPlayerResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    player_count: int = Field(ge=0)
    result: int | None = None


class SteamPlayerEnvelope(BaseModel):
    model_config = ConfigDict(extra="ignore")

    response: SteamPlayerResponse


class SteamPlayerRateLimitError(ApplicationError):
    pass


class SteamPlayerCountClient:
    def __init__(
        self,
        base_url: str,
        timeout_seconds: float,
        max_retries: int = 2,
        retry_delay_seconds: float = 0.5,
        client: httpx.AsyncClient | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds
        self._max_retries = max_retries
        self._retry_delay = retry_delay_seconds
        self._client = client
        self._owned_client: httpx.AsyncClient | None = None
        self._sleep = sleep

    async def fetch_player_count(self, appid: int) -> int | None:
        if appid <= 0:
            raise ApplicationError("Steam app_id pozitif bir tam sayı olmalıdır")

        client = self._client or self._owned_client
        if client is None:
            self._owned_client = httpx.AsyncClient()
            client = self._owned_client

        for attempt in range(self._max_retries + 1):
            try:
                response = await client.get(
                    f"{self._base_url}/ISteamUserStats/GetNumberOfCurrentPlayers/v1/",
                    params={"appid": appid},
                    timeout=self._timeout,
                )
            except httpx.TimeoutException as exc:
                if attempt < self._max_retries:
                    await self._sleep(self._backoff(attempt))
                    continue
                logger.error("Steam player-count timeout for appid=%d", appid)
                raise ApplicationError(
                    "Steam oyuncu sayısı isteği zaman aşımına uğradı", status_code=504
                ) from exc
            except httpx.RequestError as exc:
                if attempt < self._max_retries:
                    await self._sleep(self._backoff(attempt))
                    continue
                logger.error(
                    "Steam player-count connection error for appid=%d: %s",
                    appid,
                    type(exc).__name__,
                )
                raise ApplicationError(
                    "Steam oyuncu sayısı servisine bağlanılamadı", status_code=502
                ) from exc

            if response.status_code == 429:
                if attempt < self._max_retries:
                    await self._sleep(self._retry_after(response, attempt))
                    continue
                logger.warning("Steam player-count rate limit for appid=%d", appid)
                raise SteamPlayerRateLimitError(
                    "Steam oyuncu sayısı servisi rate limit uyguladı", status_code=503
                )
            if response.status_code >= 500 and attempt < self._max_retries:
                await self._sleep(self._backoff(attempt))
                continue
            if response.is_error:
                logger.error(
                    "Steam player-count HTTP error for appid=%d: status=%d",
                    appid,
                    response.status_code,
                )
                raise ApplicationError(
                    f"Steam oyuncu sayısı servisi HTTP {response.status_code} hatası döndürdü",
                    status_code=502,
                )
            return self._parse(appid, response)

        raise AssertionError("unreachable")

    async def aclose(self) -> None:
        if self._owned_client is not None:
            await self._owned_client.aclose()
            self._owned_client = None

    def _parse(self, appid: int, response: httpx.Response) -> int | None:
        try:
            payload = response.json()
        except ValueError as exc:
            logger.error("Steam player-count JSON parse error for appid=%d", appid)
            raise ApplicationError(
                "Steam oyuncu sayısı servisi geçersiz JSON döndürdü", status_code=502
            ) from exc

        raw_response = payload.get("response") if isinstance(payload, dict) else None
        if isinstance(raw_response, dict) and "player_count" not in raw_response:
            logger.info("Steam player count unavailable for appid=%d", appid)
            return None
        try:
            return SteamPlayerEnvelope.model_validate(payload).response.player_count
        except ValidationError as exc:
            logger.error("Steam player-count validation error for appid=%d", appid)
            raise ApplicationError(
                "Steam oyuncu sayısı cevabı beklenen yapıda değil", status_code=502
            ) from exc

    def _backoff(self, attempt: int) -> float:
        return self._retry_delay * (2**attempt)

    def _retry_after(self, response: httpx.Response, attempt: int) -> float:
        try:
            return min(float(response.headers.get("retry-after", "")), 30.0)
        except ValueError:
            return self._backoff(attempt)
