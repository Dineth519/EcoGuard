# EcoGuard

EcoGuard is a personal project for learning practical software and data
engineering by exploring air quality around Colombo and Kelaniya, Sri Lanka.
It is being built one small, testable milestone at a time.

## Current status

The first data pipeline is implemented. It fetches hourly PM2.5 and PM10
forecasts from the [Open-Meteo Air Quality API](https://open-meteo.com/en/docs/air-quality-api),
saves each raw response, checks and normalizes the hourly data, then writes a
CSV snapshot.

This is a forecast-data pipeline, not a local air-quality sensor integration.
Open-Meteo's air-quality values are model-based forecasts and should not be
treated as ground-truth measurements for model training.

## Run it

You need Docker and Docker Compose. From the project root:

```bash
docker compose build
docker compose run --rm ecoguard
```

The default run requests a one-day forecast for Colombo. Each run writes a
timestamped JSON response under `data/raw/open_meteo/` and a matching CSV under
`data/processed/open_meteo/`. The raw response is kept for inspection and as
input for future reprocessing. Generated snapshots are excluded from Git and
Docker build context.

Optional arguments can change the location and forecast horizon:

```bash
docker compose run --rm ecoguard \
  --location Kelaniya \
  --latitude 6.9553 \
  --longitude 79.9210 \
  --forecast-days 2
```

Run the automated tests in the same container:

```bash
docker compose run --rm --entrypoint python ecoguard \
  -m unittest discover -s tests -v
```

The processed CSV includes the requested coordinates, the model-grid
coordinates returned by the API, fetch time, forecast-valid time, pollutant
values, units, and source/data-type labels. Missing pollutant values are kept
as empty CSV cells; invalid timestamps, mismatched arrays, negative values,
and non-finite values cause the pipeline to fail explicitly.

## View the CSV in a webpage

After collecting data, start the simple CSV viewer:

```bash
docker compose up --build web
```

Open [http://localhost:8000](http://localhost:8000). The page displays the
latest CSV from `data/processed/open_meteo/`; it does not fetch new data or
calculate a current AQI status. Stop the server with `Ctrl+C`.

## Plot the latest forecast

After collecting data, create a PNG line chart for the latest processed CSV:

```bash
docker compose run --rm --entrypoint python ecoguard \
  -m ecoguard.plotting
```

The chart is saved under `data/plots/` and shows forecast PM2.5 and PM10 by
valid time. To plot a specific CSV instead, pass `--input path/to/file.csv`.
This is a simple way to inspect the collected forecast; it is not a dashboard
or a pollution trend analysis.

## Project layout

```text
src/ecoguard/
  collectors/open_meteo.py       # Fetches forecast data
  processors/air_quality.py      # Validates and normalizes responses
  pipeline.py                    # CLI and pipeline orchestration
  plotting.py                    # Writes a PNG chart from a processed CSV
tests/
  fixtures/                      # Saved API response used by tests
data/
  raw/open_meteo/                # Collected JSON snapshots (generated)
  processed/open_meteo/          # Normalized CSV snapshots (generated)
```

## Next milestones

- [x] Run the project in Docker.
- [x] Fetch one location's forecast and preserve the raw response.
- [x] Validate and normalize the hourly data; cover the pipeline with tests.
- [x] Plot PM2.5 and PM10 from a processed forecast CSV.
- [ ] Inspect repeated runs and data availability; decide whether measured
  station data is needed for the eventual prediction goal.
- [ ] Build a simple forecasting baseline only after suitable historical
  measurements are available, and evaluate it with time-ordered splits.
- [ ] Consider a database, scheduled collection, API, or dashboard when the
  data workflow gives a concrete reason to add one.

## Current tools

| Area | Choice |
|---|---|
| Language | Python 3.12 |
| Container | Docker and Docker Compose |
| HTTP client | `httpx` |
| Data handling | `pandas` |
| Data source | Open-Meteo Air Quality API |

Keep the project focused on learning: add each tool when the next milestone
needs it, rather than starting with a large architecture.
