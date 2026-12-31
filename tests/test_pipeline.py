import json
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest

import httpx
import pandas as pd

from ecoguard.pipeline import run_pipeline
from ecoguard.plotting import find_latest_csv, plot_forecast
from ecoguard.processors.air_quality import normalize_response

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "open_meteo_air_quality.json"


class PipelineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.response = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.fetched_at = datetime(2026, 12, 31, 11, 0, tzinfo=timezone.utc)

    def test_pipeline_saves_raw_response_and_normalized_rows(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.url.params["timezone"], "UTC")
            self.assertEqual(request.url.params["hourly"], "pm2_5,pm10")
            return httpx.Response(200, json=self.response)

        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            with httpx.Client(transport=httpx.MockTransport(handler)) as client:
                raw_path, processed_path = run_pipeline(
                    client,
                    location="Colombo",
                    latitude=6.9271,
                    longitude=79.8612,
                    forecast_days=1,
                    raw_dir=root / "raw",
                    processed_dir=root / "processed",
                    fetched_at=self.fetched_at,
                )

            raw_snapshot = json.loads(raw_path.read_text(encoding="utf-8"))
            processed = pd.read_csv(processed_path)

        self.assertEqual(raw_snapshot["response"], self.response)
        self.assertEqual(raw_snapshot["data_type"], "model_forecast")
        self.assertEqual(len(processed), 2)
        self.assertEqual(processed.loc[0, "valid_time_utc"], "2026-12-31T00:00:00Z")
        self.assertEqual(processed.loc[0, "pm2_5"], 6.6)
        self.assertEqual(processed.loc[0, "pm10_unit"], "μg/m³")
        self.assertEqual(processed.loc[0, "grid_latitude"], 6.9000015)
        self.assertEqual(processed.loc[0, "fetched_at_utc"], "2026-12-31T11:00:00.000000Z")

    def test_processor_rejects_misaligned_hourly_values(self) -> None:
        snapshot = {
            "location": "Colombo",
            "fetched_at_utc": "2026-12-31T11:00:00Z",
            "request": {"latitude": 6.9271, "longitude": 79.8612},
            "response": self.response,
        }
        snapshot["response"]["hourly"]["pm10"].pop()

        with self.assertRaisesRegex(ValueError, "must align"):
            normalize_response(snapshot)

    def test_processor_rejects_negative_pollutant_values(self) -> None:
        snapshot = {
            "location": "Colombo",
            "fetched_at_utc": "2026-12-31T11:00:00Z",
            "request": {"latitude": 6.9271, "longitude": 79.8612},
            "response": self.response,
        }
        snapshot["response"]["hourly"]["pm2_5"][0] = -1

        with self.assertRaisesRegex(ValueError, "cannot be negative"):
            normalize_response(snapshot)

    def test_processor_rejects_non_finite_pollutant_values(self) -> None:
        snapshot = {
            "location": "Colombo",
            "fetched_at_utc": "2026-12-31T11:00:00Z",
            "request": {"latitude": 6.9271, "longitude": 79.8612},
            "response": self.response,
        }
        snapshot["response"]["hourly"]["pm10"][0] = float("inf")

        with self.assertRaisesRegex(ValueError, "must be finite"):
            normalize_response(snapshot)

    def test_plotter_saves_chart_for_processed_forecast(self) -> None:
        snapshot = {
            "location": "Colombo",
            "fetched_at_utc": "2026-12-31T11:00:00Z",
            "request": {"latitude": 6.9271, "longitude": 79.8612},
            "response": self.response,
        }
        dataframe = normalize_response(snapshot)

        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            input_path = root / "forecast.csv"
            output_path = root / "plots" / "forecast.png"
            dataframe.to_csv(input_path, index=False)

            saved_path = plot_forecast(input_path, output_path)

            self.assertEqual(saved_path, output_path)
            self.assertGreater(saved_path.stat().st_size, 0)

    def test_latest_csv_fails_clearly_when_directory_is_empty(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            with self.assertRaisesRegex(FileNotFoundError, "run the data pipeline first"):
                find_latest_csv(Path(temporary_directory))


if __name__ == "__main__":
    unittest.main()
