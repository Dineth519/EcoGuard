"""Collector for the Open-Meteo Air Quality API."""

from typing import Any

import httpx

API_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"


def fetch_air_quality(
    client: httpx.Client,
    *,
    latitude: float,
    longitude: float,
    forecast_days: int,
) -> tuple[dict[str, Any], dict[str, str | float | int]]:
    """Fetch an hourly PM2.5/PM10 forecast and return its response and request."""
    if not -90 <= latitude <= 90:
        raise ValueError("latitude must be between -90 and 90")
    if not -180 <= longitude <= 180:
        raise ValueError("longitude must be between -180 and 180")
    if not 1 <= forecast_days <= 7:
        raise ValueError("forecast_days must be between 1 and 7")

    params: dict[str, str | float | int] = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": "pm2_5,pm10",
        "forecast_days": forecast_days,
        "timezone": "UTC",
    }
    response = client.get(API_URL, params=params)
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError("Open-Meteo returned a JSON response that is not an object")

    return payload, params
