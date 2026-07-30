import asyncio
import json
import logging
from collections.abc import Callable
from unittest.mock import AsyncMock

import httpx
import pytest
from pydantic import SecretStr

from app.core.exceptions import ApplicationError
from app.integrations.steam import SteamApp, SteamClient
from app.services.game_sync import SteamGameSyncService


def run_client(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    api_key: str | None = "test-key",
    max_pages: int = 100,
) -> list[SteamApp]:
    async def run() -> list[SteamApp]:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        ) as http_client:
            return await SteamClient(
                "https://steam.test",
                SecretStr(api_key) if api_key is not None else None,
                1,
                max_pages=max_pages,
                client=http_client,
            ).fetch_apps()

    return asyncio.run(run())


def test_steam_client_fetches_games_with_service_input_json(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/IStoreService/GetAppList/v1/"
        assert request.method == "GET"
        assert "test-key" not in str(request.url)
        assert request.headers["x-webapi-key"] == "test-key"
        assert request.url.params["format"] == "json"
        input_data = json.loads(request.url.params["input_json"])
        assert input_data == {
            "include_games": True,
            "include_dlc": False,
            "include_software": False,
            "include_videos": False,
            "include_hardware": False,
            "last_appid": 0,
            "max_results": 50000,
        }
        return httpx.Response(
            200,
            json={
                "response": {
                    "apps": [{"appid": 10, "name": "Counter-Strike"}],
                    "have_more_results": False,
                    "last_appid": 10,
                }
            },
        )

    with caplog.at_level(logging.INFO, logger="app.integrations.steam"):
        assert run_client(handler) == [SteamApp(appid=10, name="Counter-Strike")]
    assert "Steam bağlantısı başarılı. Toplam oyun: 1" in caplog.text
    assert "1. Counter-Strike" in caplog.text
    assert "test-key" not in caplog.text


def test_steam_client_rejects_missing_api_key_without_http_call() -> None:
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200)

    with pytest.raises(ApplicationError) as error:
        run_client(handler, api_key=None)

    assert error.value.status_code == 503
    assert "STEAM_API_KEY" in error.value.message
    assert called is False


@pytest.mark.parametrize(
    ("status_code", "expected_message"),
    [
        (401, "Steam API 401 Unauthorized: API anahtarı kabul edilmedi"),
        (403, "Steam API 403 Forbidden: API anahtarının bu çağrıya yetkisi yok"),
    ],
)
def test_steam_client_reports_invalid_or_unauthorized_key(
    status_code: int, expected_message: str
) -> None:
    with pytest.raises(ApplicationError) as error:
        run_client(lambda request: httpx.Response(status_code))

    assert error.value.status_code == 502
    assert error.value.message == expected_message
    assert "test-key" not in error.value.message


def test_steam_client_reports_timeout() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    with pytest.raises(ApplicationError) as error:
        run_client(handler)

    assert error.value.status_code == 504
    assert error.value.message == "Steam API isteği zaman aşımına uğradı"


def test_steam_client_accepts_empty_results() -> None:
    result = run_client(
        lambda request: httpx.Response(
            200,
            json={
                "response": {
                    "apps": [],
                    "have_more_results": False,
                    "last_appid": 0,
                }
            },
        )
    )

    assert result == []


def test_steam_client_treats_missing_have_more_as_final_page() -> None:
    result = run_client(
        lambda request: httpx.Response(
            200,
            json={"response": {"apps": [{"appid": 10, "name": "Final"}]}},
        )
    )

    assert result == [SteamApp(appid=10, name="Final")]


def test_steam_client_fetches_all_pages() -> None:
    requested_cursors: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        cursor = json.loads(request.url.params["input_json"])["last_appid"]
        requested_cursors.append(cursor)
        if cursor == 0:
            return httpx.Response(
                200,
                json={
                    "response": {
                        "apps": [{"appid": 10, "name": "First"}],
                        "have_more_results": True,
                        "last_appid": 10,
                    }
                },
            )
        return httpx.Response(
            200,
            json={
                "response": {
                    "apps": [{"appid": 20, "name": "Second"}],
                    "have_more_results": False,
                    "last_appid": 20,
                }
            },
        )

    assert run_client(handler) == [
        SteamApp(appid=10, name="First"),
        SteamApp(appid=20, name="Second"),
    ]
    assert requested_cursors == [0, 10]


def test_steam_client_stops_when_pagination_cursor_does_not_advance() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "response": {
                    "apps": [{"appid": 10, "name": "First"}],
                    "have_more_results": True,
                    "last_appid": 0,
                }
            },
        )

    with pytest.raises(ApplicationError) as error:
        run_client(handler)

    assert "sayfalama anahtarı ilerlemedi" in error.value.message


def test_steam_client_reports_invalid_json() -> None:
    with pytest.raises(ApplicationError) as error:
        run_client(
            lambda request: httpx.Response(
                200, content=b"not-json", headers={"content-type": "application/json"}
            )
        )

    assert error.value.message == "Steam API geçersiz JSON döndürdü"


def test_steam_client_reports_http_error() -> None:
    with pytest.raises(ApplicationError) as error:
        run_client(lambda request: httpx.Response(500))

    assert error.value.message == "Steam API HTTP 500 hatası döndürdü"


def test_steam_client_reports_not_found_separately() -> None:
    with pytest.raises(ApplicationError) as error:
        run_client(lambda request: httpx.Response(404))

    assert error.value.message == (
        "Steam API 404 Not Found: GetAppList endpoint'i bulunamadı"
    )


def test_steam_client_reports_service_error_without_exposing_details() -> None:
    with pytest.raises(ApplicationError) as error:
        run_client(
            lambda request: httpx.Response(
                200, json={"error": "sensitive upstream details"}
            )
        )

    assert error.value.message == "Steam API bir servis hatası döndürdü"
    assert "sensitive" not in error.value.message


def test_steam_client_reports_missing_response_fields() -> None:
    with pytest.raises(ApplicationError) as error:
        run_client(lambda request: httpx.Response(200, json={"response": {}}))

    assert "gerekli alanlar eksik" in error.value.message


def test_sync_normalizes_deduplicates_and_saves_games() -> None:
    client = AsyncMock()
    client.fetch_apps.return_value = [
        SteamApp(appid=10, name="  Counter-Strike  "),
        SteamApp(appid=20, name="Team   Fortress Classic"),
        SteamApp(appid=10, name="Counter-Strike"),
        SteamApp(appid=0, name="Invalid"),
        SteamApp(appid=30, name="   "),
    ]
    repository = AsyncMock()
    repository.upsert_many.return_value = 2

    result = asyncio.run(SteamGameSyncService(client, repository).sync())

    saved_games = repository.upsert_many.await_args.args[0]
    assert [game.model_dump() for game in saved_games] == [
        {"source": "steam", "external_id": "10", "name": "Counter-Strike"},
        {
            "source": "steam",
            "external_id": "20",
            "name": "Team Fortress Classic",
        },
    ]
    assert result.model_dump() == {
        "source": "steam",
        "received": 5,
        "normalized": 2,
        "saved": 2,
    }
