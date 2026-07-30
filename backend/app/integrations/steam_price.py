import asyncio
import logging
from collections.abc import Awaitable, Callable

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.exceptions import ApplicationError

logger = logging.getLogger(__name__)


class SteamPriceOverview(BaseModel):
    model_config = ConfigDict(extra="ignore")

    currency: str = Field(min_length=1, max_length=8)
    initial: int = Field(ge=0)
    final: int = Field(ge=0)
    discount_percent: int = Field(default=0, ge=0, le=100)


class SteamStoreData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    is_free: bool = False
    price_overview: SteamPriceOverview | None = None


class SteamStoreEnvelope(BaseModel):
    model_config = ConfigDict(extra="ignore")

    success: bool
    data: SteamStoreData | None = None


class SteamPrice(BaseModel):
    current_price: int | None
    original_price: int | None
    discount_percent: int = Field(ge=0, le=100)
    currency: str | None
    is_free: bool


class SteamStoreRateLimitError(ApplicationError):
    pass


class SteamPriceClient:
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

    async def fetch_price(self, appid: int, country_code: str) -> SteamPrice | None:
        client = self._client or self._owned_client
        if client is None:
            self._owned_client = httpx.AsyncClient()
            client = self._owned_client

        for attempt in range(self._max_retries + 1):
            try:
                response = await client.get(
                    f"{self._base_url}/api/appdetails",
                    params={
                        "appids": appid,
                        "cc": country_code.upper(),
                        "filters": "basic,price_overview",
                    },
                    timeout=self._timeout,
                )
            except httpx.TimeoutException as exc:
                if attempt < self._max_retries:
                    await self._sleep(self._backoff(attempt))
                    continue
                logger.error("Steam Store timeout for appid=%d", appid)
                raise ApplicationError(
                    "Steam fiyat isteği zaman aşımına uğradı", status_code=504
                ) from exc
            except httpx.RequestError as exc:
                if attempt < self._max_retries:
                    await self._sleep(self._backoff(attempt))
                    continue
                logger.error(
                    "Steam Store connection error for appid=%d: %s",
                    appid,
                    type(exc).__name__,
                )
                raise ApplicationError(
                    "Steam fiyat servisine bağlanılamadı", status_code=502
                ) from exc

            if response.status_code == 429:
                if attempt < self._max_retries:
                    await self._sleep(self._retry_after(response, attempt))
                    continue
                logger.warning("Steam Store rate limit reached for appid=%d", appid)
                raise SteamStoreRateLimitError(
                    "Steam fiyat servisi rate limit uyguladı", status_code=503
                )
            if response.status_code >= 500 and attempt < self._max_retries:
                await self._sleep(self._backoff(attempt))
                continue
            if response.is_error:
                logger.error(
                    "Steam Store HTTP error for appid=%d: status=%d",
                    appid,
                    response.status_code,
                )
                raise ApplicationError(
                    f"Steam fiyat servisi HTTP {response.status_code} hatası döndürdü",
                    status_code=502,
                )

            return self._parse(appid, response)

        raise AssertionError("unreachable")

    async def aclose(self) -> None:
        if self._owned_client is not None:
            await self._owned_client.aclose()
            self._owned_client = None

    def _parse(self, appid: int, response: httpx.Response) -> SteamPrice | None:
        try:
            payload = response.json()
        except ValueError as exc:
            logger.error("Steam Store JSON parse error for appid=%d", appid)
            raise ApplicationError(
                "Steam fiyat servisi geçersiz JSON döndürdü", status_code=502
            ) from exc

        try:
            envelope = SteamStoreEnvelope.model_validate(payload[str(appid)])
        except (KeyError, ValidationError) as exc:
            logger.error("Steam Store validation error for appid=%d", appid)
            raise ApplicationError(
                "Steam fiyat cevabı beklenen yapıda değil", status_code=502
            ) from exc

        if not envelope.success or envelope.data is None:
            return None
        if envelope.data.is_free:
            return SteamPrice(
                current_price=0,
                original_price=0,
                discount_percent=0,
                currency=None,
                is_free=True,
            )
        price = envelope.data.price_overview
        if price is None:
            return None
        return SteamPrice(
            current_price=price.final,
            original_price=price.initial,
            discount_percent=price.discount_percent,
            currency=price.currency.upper(),
            is_free=False,
        )

    def _backoff(self, attempt: int) -> float:
        return self._retry_delay * (2**attempt)

    def _retry_after(self, response: httpx.Response, attempt: int) -> float:
        try:
            return min(float(response.headers.get("retry-after", "")), 30.0)
        except ValueError:
            return self._backoff(attempt)
