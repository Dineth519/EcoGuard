"""Run the first EcoGuard collection and normalization pipeline."""

import argparse
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import re
from typing import Any

import httpx

from ecoguard.collectors.open_meteo import fetch_air_quality
from ecoguard.processors.air_quality import normalize_response

DEFAULT_LATITUDE = 6.9271
DEFAULT_LONGITUDE = 79.8612
DEFAULT_RAW_DIR = Path("data/raw/open_meteo")
DEFAULT_PROCESSED_DIR = Path("data/processed/open_meteo")
logger = logging.getLogger("ecoguard")


def run_pipeline(
    client: httpx.Client,
    *,
    location: str,
    latitude: float,
    longitude: float,
    forecast_days: int,
    raw_dir: Path,
    processed_dir: Path,
    fetched_at: datetime | None = None,
) -> tuple[Path, Path]:
    """Collect a forecast, preserve its raw response, and write normalized CSV."""
    timestamp = fetched_at or datetime.now(timezone.utc)
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("fetched_at must be timezone-aware")
    timestamp = timestamp.astimezone(timezone.utc)
    fetched_at_utc = timestamp.isoformat(timespec="microseconds").replace("+00:00", "Z")
    snapshot_id = timestamp.strftime("%Y%m%dT%H%M%S%fZ")
    location_slug = re.sub(r"[^a-z0-9]+", "_", location.lower()).strip("_")
    if not location_slug:
        raise ValueError("location must contain at least one letter or number")

    response, request = fetch_air_quality(
        client,
        latitude=latitude,
        longitude=longitude,
        forecast_days=forecast_days,
    )
    snapshot: dict[str, Any] = {
        "source": "Open-Meteo Air Quality API",
        "data_type": "model_forecast",
        "location": location,
        "fetched_at_utc": fetched_at_utc,
        "request": request,
        "response": response,
    }

    raw_path = raw_dir / f"open_meteo_{location_slug}_{snapshot_id}.json"
    processed_path = processed_dir / f"open_meteo_{location_slug}_{snapshot_id}.csv"
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")

    dataframe = normalize_response(snapshot)
    processed_path.parent.mkdir(parents=True, exist_ok=True)
    dataframe.to_csv(processed_path, index=False)
    return raw_path, processed_path


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch and normalize an Open-Meteo air-quality forecast."
    )
    parser.add_argument("--location", default="Colombo", help="Human-readable location label")
    parser.add_argument("--latitude", type=float, default=DEFAULT_LATITUDE)
    parser.add_argument("--longitude", type=float, default=DEFAULT_LONGITUDE)
    parser.add_argument(
        "--forecast-days",
        type=int,
        default=1,
        help="Forecast horizon from 1 to 7 days (default: 1)",
    )
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--processed-dir", type=Path, default=DEFAULT_PROCESSED_DIR)
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = _parse_args()

    with httpx.Client(timeout=httpx.Timeout(30.0)) as client:
        raw_path, processed_path = run_pipeline(
            client,
            location=args.location,
            latitude=args.latitude,
            longitude=args.longitude,
            forecast_days=args.forecast_days,
            raw_dir=args.raw_dir,
            processed_dir=args.processed_dir,
        )

    logger.info("Saved raw API response to %s", raw_path)
    with processed_path.open(encoding="utf-8") as processed_file:
        row_count = sum(1 for _ in processed_file) - 1
    logger.info("Saved %s normalized hourly rows to %s", row_count, processed_path)


if __name__ == "__main__":
    main()
