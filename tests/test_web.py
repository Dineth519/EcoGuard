import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from ecoguard.web import app


class CsvViewerTests(unittest.TestCase):
    def test_page_displays_csv_rows(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            data_dir = Path(temporary_directory)
            csv_path = data_dir / "colombo.csv"
            csv_path.write_text(
                "location,pm2_5,pm10\nColombo,12.5,20.0\n",
                encoding="utf-8",
            )

            with patch("ecoguard.web.DATA_DIR", data_dir):
                response = TestClient(app).get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Colombo · CSV data", response.text)
        self.assertIn("12.5", response.text)
        self.assertIn("20.0", response.text)
        self.assertIn("model forecasts", response.text)

    def test_page_explains_when_no_csv_exists(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            with patch("ecoguard.web.DATA_DIR", Path(temporary_directory)):
                response = TestClient(app).get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("No processed CSV found", response.text)
        self.assertIn("Run the EcoGuard data pipeline first", response.text)


if __name__ == "__main__":
    unittest.main()
