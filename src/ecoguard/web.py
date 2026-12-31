"""A small webpage for viewing the latest processed CSV."""

from html import escape
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
import pandas as pd

DATA_DIR = Path("data/processed/open_meteo")
app = FastAPI(title="EcoGuard CSV Viewer")


def _latest_csv() -> Path | None:
    csv_files = list(DATA_DIR.glob("*.csv"))
    if not csv_files:
        return None
    return max(csv_files, key=lambda path: path.stat().st_mtime)


@app.get("/", response_class=HTMLResponse)
def show_latest_csv() -> HTMLResponse:
    csv_path = _latest_csv()
    if csv_path is None:
        content = """
        <section class="empty">
          <h2>No processed CSV found</h2>
          <p>Run the EcoGuard data pipeline first, then refresh this page.</p>
        </section>
        """
        details = ""
    else:
        dataframe = pd.read_csv(csv_path)
        if dataframe.empty:
            content = '<p class="empty">The latest CSV has no rows.</p>'
        else:
            content = dataframe.to_html(
                index=False,
                border=0,
                classes="data-table",
                escape=True,
                na_rep="—",
            )
        location = (
            escape(str(dataframe["location"].iloc[0]))
            if "location" in dataframe.columns and not dataframe.empty
            else "Air quality"
        )
        details = (
            f'<p class="file-info">Showing <strong>{escape(csv_path.name)}</strong>'
            f' · {len(dataframe)} rows</p>'
        )
        content = f"<h2>{location} · CSV data</h2>{content}"

    page = f"""<!doctype html>
    <html lang="en">
      <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>EcoGuard CSV Viewer</title>
        <style>
          body {{ margin: 0; background: #f3f6f1; color: #17251e;
                 font: 15px system-ui, sans-serif; }}
          main {{ max-width: 1200px; margin: 40px auto; padding: 0 20px; }}
          h1 {{ margin-bottom: 8px; }}
          .intro, .file-info {{ color: #66736b; }}
          .table-wrap {{ overflow-x: auto; margin-top: 20px; background: white;
                         border: 1px solid #e2e9e1; border-radius: 12px; }}
          table {{ width: 100%; border-collapse: collapse; white-space: nowrap; }}
          th, td {{ padding: 12px 14px; text-align: left;
                    border-bottom: 1px solid #e8ede7; }}
          th {{ background: #e4f0e7; color: #1c6a4a; }}
          tr:last-child td {{ border-bottom: 0; }}
          .empty {{ margin-top: 24px; padding: 20px; background: white;
                    border-radius: 12px; }}
        </style>
      </head>
      <body>
        <main>
          <h1>EcoGuard</h1>
          <p class="intro">Latest processed air-quality data from the CSV.
          These values are model forecasts, not local sensor measurements.</p>
          {details}
          <div class="table-wrap">{content}</div>
        </main>
      </body>
    </html>"""
    return HTMLResponse(page)
