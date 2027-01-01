"""Step 1 of the London transport reliability pipeline.

Each run takes one snapshot of TfL line status and:
  1. saves the untouched API response as a raw JSON file
  2. loads one row per line status into a local SQLite database

Setup:  pip install requests
Run:    python tfl_ingest.py
Key:    optional, set the TFL_APP_KEY environment variable (never put it in code)

Powered by TfL Open Data
"""

import json
import logging
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = os.getenv("TFL_BASE_URL", "https://api.tfl.gov.uk")
MODES = "tube,dlr,overground,elizabeth-line"
DATA_DIR = Path(os.getenv("DATA_DIR", "data"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("tfl_ingest")
# urllib3's retry warnings print the full URL, which would leak the API key into logs
logging.getLogger("urllib3").setLevel(logging.ERROR)


def fetch_line_status() -> list[dict]:
    """Call the API, retrying on rate limits and temporary server errors."""
    session = requests.Session()
    retry = Retry(total=4, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.mount("http://", HTTPAdapter(max_retries=retry))

    app_key = os.getenv("TFL_APP_KEY")
    params = {"app_key": app_key} if app_key else {}
    response = session.get(f"{BASE_URL}/Line/Mode/{MODES}/Status", params=params, timeout=30)
    response.raise_for_status()

    lines = response.json()
    if not lines:
        raise ValueError("TfL returned no lines")
    return lines


def save_raw(lines: list[dict], snapshot_at: datetime) -> Path:
    """Keep the original response, so tables can always be rebuilt from it."""
    folder = DATA_DIR / "raw" / "line_status" / f"date={snapshot_at:%Y-%m-%d}"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{snapshot_at:%H%M%S}.json"
    path.write_text(json.dumps(lines), encoding="utf-8")
    return path


def to_rows(lines: list[dict], snapshot_at: datetime) -> list[tuple]:
    """Flatten the nested JSON. A line can have several statuses at once."""
    return [
        (
            snapshot_at.isoformat(timespec="seconds"),
            line["id"],
            line["name"],
            line["modeName"],
            position,
            status["statusSeverity"],
            status["statusSeverityDescription"],
            status.get("reason"),  # missing when the service is good
        )
        for line in lines
        for position, status in enumerate(line["lineStatuses"])
    ]


def load(rows: list[tuple]) -> None:
    """Insert rows. The primary key means a repeated load can't create duplicates."""
    connection = sqlite3.connect(DATA_DIR / "tfl.db")
    try:
        with connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS line_status (
                    snapshot_at      TEXT    NOT NULL,  -- UTC
                    line_id          TEXT    NOT NULL,
                    line_name        TEXT    NOT NULL,
                    mode             TEXT    NOT NULL,
                    status_position  INTEGER NOT NULL,
                    severity         INTEGER NOT NULL,
                    severity_label   TEXT    NOT NULL,
                    reason           TEXT,
                    PRIMARY KEY (snapshot_at, line_id, status_position)
                )
                """
            )
            connection.executemany(
                "INSERT OR REPLACE INTO line_status VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows
            )
    finally:
        connection.close()


def main() -> int:
    try:
        lines = fetch_line_status()
    except requests.RequestException as error:
        # Log the type only: the full message can contain the URL with your key in it
        status = getattr(error.response, "status_code", "no response")
        log.error("TfL request failed: %s (%s)", type(error).__name__, status)
        return 1
    snapshot_at = datetime.now(timezone.utc)
    raw_path = save_raw(lines, snapshot_at)
    rows = to_rows(lines, snapshot_at)
    load(rows)
    log.info("Saved %s and loaded %d rows for %d lines", raw_path, len(rows), len(lines))
    return 0


if __name__ == "__main__":

    sys.exit(main()) #done till here