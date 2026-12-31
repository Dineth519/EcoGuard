"""Validation and normalization for Open-Meteo air-quality responses."""

from collections.abc import Mapping
from math import isfinite
from typing import Any

import pandas as pd

SOURCE = "Open-Meteo Air Quality API"
DATA_TYPE = "model_forecast"
POLLUTANTS = ("pm2_5", "pm10")


def normalize_response(snapshot: Mapping[str, Any]) -> pd.DataFrame:
    """Validate a saved API snapshot and convert its hourly series to tabular form."""
    required_metadata = (
        "location",
        "fetched_at_utc",
        "request",
        "response",
    )
    missing_metadata = [key for key in required_metadata if key not in snapshot]
    if missing_metadata:
        raise ValueError(f"Snapshot is missing metadata: {', '.join(missing_metadata)}")

    response = snapshot["response"]
    if not isinstance(response, Mapping):
        raise ValueError("Snapshot response must be a JSON object")

    hourly = response.get("hourly")
    units = response.get("hourly_units")
    if not isinstance(hourly, Mapping) or not isinstance(units, Mapping):
        raise ValueError("Response must contain hourly data and hourly_units objects")

    required_hourly = ("time", *POLLUTANTS)
    missing_hourly = [key for key in required_hourly if key not in hourly]
    if missing_hourly:
        raise ValueError(f"Hourly data is missing fields: {', '.join(missing_hourly)}")
    missing_units = [key for key in POLLUTANTS if not units.get(key)]
    if missing_units:
        raise ValueError(f"Hourly units are missing fields: {', '.join(missing_units)}")

    times = hourly["time"]
    if not isinstance(times, list) or not times:
        raise ValueError("Hourly time data must be a non-empty list")
    if any(not isinstance(value, str) or not value for value in times):
        raise ValueError("Hourly time values must be non-empty timestamp strings")
    if response.get("utc_offset_seconds") != 0:
        raise ValueError("Response timestamps are not in UTC")

    values: dict[str, pd.Series] = {}
    for field in POLLUTANTS:
        field_values = hourly[field]
        if not isinstance(field_values, list) or len(field_values) != len(times):
            raise ValueError(f"Hourly {field} values must align with the time values")
        if any(
            value is not None
            and (isinstance(value, bool) or not isinstance(value, (int, float)))
            for value in field_values
        ):
            raise ValueError(f"Hourly {field} values must be numeric or null")
        try:
            numeric_values = pd.to_numeric(pd.Series(field_values), errors="raise")
        except (TypeError, ValueError) as error:
            raise ValueError(f"Hourly {field} values must be numeric or null") from error

        non_null_values = numeric_values.dropna()
        if any(not isfinite(value) for value in non_null_values):
            raise ValueError(f"Hourly {field} values must be finite")
        if (non_null_values < 0).any():
            raise ValueError(f"Hourly {field} values cannot be negative")
        values[field] = numeric_values

    try:
        valid_times = pd.to_datetime(times, utc=True, errors="raise")
    except (TypeError, ValueError) as error:
        raise ValueError("Hourly time values must be valid timestamps") from error
    if valid_times.isna().any():
        raise ValueError("Hourly time values cannot be null")
    if valid_times.has_duplicates:
        raise ValueError("Hourly time values must be unique")
    if not valid_times.is_monotonic_increasing:
        raise ValueError("Hourly time values must be in ascending order")

    request = snapshot["request"]
    if not isinstance(request, Mapping):
        raise ValueError("Snapshot request metadata must be an object")
    try:
        requested_latitude = float(request["latitude"])
        requested_longitude = float(request["longitude"])
        grid_latitude = float(response["latitude"])
        grid_longitude = float(response["longitude"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("Request and response must include valid coordinates") from error
    coordinates = (
        requested_latitude,
        requested_longitude,
        grid_latitude,
        grid_longitude,
    )
    if any(not isfinite(coordinate) for coordinate in coordinates):
        raise ValueError("Request and response coordinates must be finite")
    if not -90 <= requested_latitude <= 90 or not -90 <= grid_latitude <= 90:
        raise ValueError("Latitude coordinates must be between -90 and 90")
    if not -180 <= requested_longitude <= 180 or not -180 <= grid_longitude <= 180:
        raise ValueError("Longitude coordinates must be between -180 and 180")

    rows = {
        "location": [snapshot["location"]] * len(times),
        "source": [SOURCE] * len(times),
        "data_type": [DATA_TYPE] * len(times),
        "requested_latitude": [requested_latitude] * len(times),
        "requested_longitude": [requested_longitude] * len(times),
        "grid_latitude": [grid_latitude] * len(times),
        "grid_longitude": [grid_longitude] * len(times),
        "fetched_at_utc": [snapshot["fetched_at_utc"]] * len(times),
        "valid_time_utc": valid_times.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pm2_5": values["pm2_5"],
        "pm2_5_unit": [units["pm2_5"]] * len(times),
        "pm10": values["pm10"],
        "pm10_unit": [units["pm10"]] * len(times),
    }
    return pd.DataFrame(rows)
