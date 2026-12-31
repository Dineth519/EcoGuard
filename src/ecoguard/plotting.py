"""Plot a saved EcoGuard air-quality forecast CSV."""

import argparse
from math import isfinite
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

DEFAULT_INPUT_DIR = Path("data/processed/open_meteo")
DEFAULT_OUTPUT_DIR = Path("data/plots")
REQUIRED_COLUMNS = {
    "location",
    "data_type",
    "valid_time_utc",
    "pm2_5",
    "pm2_5_unit",
    "pm10",
    "pm10_unit",
}


def find_latest_csv(input_dir: Path = DEFAULT_INPUT_DIR) -> Path:
    """Return the most recently modified CSV in the processed-data directory."""
    csv_files = list(input_dir.glob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(
            f"No processed CSV files found in {input_dir}; run the data pipeline first."
        )
    return max(csv_files, key=lambda path: path.stat().st_mtime)


def plot_forecast(input_path: Path, output_path: Path) -> Path:
    """Read a processed forecast CSV and save a PM2.5/PM10 line chart."""
    dataframe = pd.read_csv(input_path)
    missing_columns = sorted(REQUIRED_COLUMNS - set(dataframe.columns))
    if missing_columns:
        raise ValueError(f"CSV is missing required columns: {', '.join(missing_columns)}")
    if dataframe.empty:
        raise ValueError("CSV contains no forecast rows")
    if set(dataframe["data_type"].dropna()) != {"model_forecast"}:
        raise ValueError("CSV must contain Open-Meteo model forecast data")
    locations = dataframe["location"].dropna().unique()
    if len(locations) != 1:
        raise ValueError("CSV must contain data for exactly one location")

    timestamps = pd.to_datetime(dataframe["valid_time_utc"], utc=True, errors="coerce")
    if timestamps.isna().any():
        raise ValueError("CSV contains invalid forecast timestamps")

    pollutants: dict[str, pd.Series] = {}
    for field in ("pm2_5", "pm10"):
        try:
            values = pd.to_numeric(dataframe[field], errors="raise")
        except (TypeError, ValueError) as error:
            raise ValueError(f"CSV {field} values must be numeric or empty") from error
        non_null_values = values.dropna()
        if any(not isfinite(value) for value in non_null_values):
            raise ValueError(f"CSV {field} values must be finite")
        if (non_null_values < 0).any():
            raise ValueError(f"CSV {field} values cannot be negative")
        pollutants[field] = values

    if all(values.isna().all() for values in pollutants.values()):
        raise ValueError("CSV has no pollutant values to plot")

    location = str(locations[0])
    pm2_5_unit = str(dataframe["pm2_5_unit"].dropna().iloc[0])
    pm10_unit = str(dataframe["pm10_unit"].dropna().iloc[0])
    output_path.parent.mkdir(parents=True, exist_ok=True)

    figure, axis = plt.subplots(figsize=(10, 5))
    try:
        axis.plot(timestamps, pollutants["pm2_5"], marker="o", label=f"PM2.5 ({pm2_5_unit})")
        axis.plot(timestamps, pollutants["pm10"], marker="o", label=f"PM10 ({pm10_unit})")
        axis.set_title(f"Air Quality Forecast - {location}")
        axis.set_xlabel("Forecast time (UTC)")
        axis.set_ylabel("Concentration")
        axis.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d %H:%M", tz=mdates.UTC))
        figure.autofmt_xdate()
        axis.grid(True, alpha=0.3)
        axis.legend()
        figure.tight_layout()
        figure.savefig(output_path, dpi=150)
    finally:
        plt.close(figure)

    return output_path


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Plot the latest processed air-quality forecast as a PNG."
    )
    parser.add_argument(
        "--input",
        type=Path,
        help="Processed CSV to plot (defaults to the most recently modified CSV).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Directory for the PNG chart (default: {DEFAULT_OUTPUT_DIR}).",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    input_path = args.input or find_latest_csv()
    output_path = args.output_dir / f"{input_path.stem}.png"
    saved_path = plot_forecast(input_path, output_path)
    print(f"Saved forecast chart to {saved_path}")


if __name__ == "__main__":
    main()
