from __future__ import annotations

import json
from datetime import datetime

from web_search_mcp import server as server_module


def test_get_current_time_returns_requested_iana_timezone() -> None:
    result = json.loads(server_module.get_current_time("Europe/Samara"))
    local = datetime.fromisoformat(result["local_datetime"])

    assert result["timezone"] == "Europe/Samara"
    assert result["date"] == local.date().isoformat()
    assert local.utcoffset() is not None
    assert local.utcoffset().total_seconds() == 4 * 60 * 60


def test_get_current_time_reports_invalid_timezone() -> None:
    result = json.loads(server_module.get_current_time("Not/A_Timezone"))
    assert "error" in result or "Ошибка" in str(result)


def test_weather_description_maps_wmo_codes() -> None:
    assert server_module._weather_description(0) == "Ясно"
    assert server_module._weather_description(3) == "Пасмурно"
    assert server_module._weather_description(95) == "Гроза"


def test_get_weather_uses_geocoding_and_forecast(monkeypatch) -> None:
    class FakeResponse:
        def __init__(self, payload):
            self.payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self.payload

    class FakeClient:
        def __init__(self, *args, **kwargs):
            self.requests = []

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def get(self, url, params):
            self.requests.append((url, params))
            if "geocoding-api" in url:
                return FakeResponse({
                    "results": [{
                        "name": "Самара",
                        "admin1": "Самарская область",
                        "country": "Россия",
                        "latitude": 53.2,
                        "longitude": 50.1,
                    }]
                })
            return FakeResponse({
                "timezone": "Europe/Samara",
                "current": {
                    "time": "2026-12-10T21:00",
                    "temperature_2m": -8,
                    "apparent_temperature": -13,
                    "relative_humidity_2m": 80,
                    "precipitation": 0,
                    "wind_speed_10m": 12,
                    "is_day": 0,
                    "weather_code": 3,
                },
                "daily": {
                    "time": ["2026-12-10"],
                    "temperature_2m_max": [-5],
                    "temperature_2m_min": [-11],
                    "precipitation_probability_max": [20],
                    "sunrise": ["08:30"],
                    "sunset": ["16:00"],
                },
            })

    monkeypatch.setattr(server_module.httpx, "Client", FakeClient)
    result = json.loads(server_module.get_weather("Самара", forecast_days=1))

    assert result["location"]["name"] == "Самара"
    assert result["location"]["timezone"] == "Europe/Samara"
    assert result["current"]["temperature_c"] == -8
    assert result["current"]["conditions"] == "Пасмурно"
    assert result["daily_forecast"][0]["temperature_min_c"] == -11
