"""Download a repeatable 10% sample of 2023 NYC 311 requests from NYC Open Data.

The sample is every request whose unique_key ends in 7. Keys are handed out in order of
arrival, so this spreads evenly over the year.

The result is kept in the repo. The city still edits old requests, and the saved Gemini answers only
fit the exact rows they were asked about. Delete the file to download a fresh sample.

  python project_b/fetch.py
"""
from __future__ import annotations

import io
import time
from pathlib import Path

import pandas as pd
import requests

URL = "https://data.cityofnewyork.us/resource/erm2-nwe9.csv"
RAW = Path(__file__).resolve().parent / "data" / "raw"
OUT = RAW / "nyc311_2023_sample.parquet"
COLUMNS = ["unique_key", "created_date", "closed_date", "agency", "agency_name", "complaint_type",
           "descriptor", "location_type", "incident_zip", "incident_address", "city", "status",
           "resolution_description", "resolution_action_updated_date", "community_board", "borough",
           "latitude", "longitude", "open_data_channel_type"]


def month(m: int) -> pd.DataFrame:
    start = f"2023-{m:02d}-01T00:00:00"
    end = f"2023-{m + 1:02d}-01T00:00:00" if m < 12 else "2024-01-01T00:00:00"
    params = {"$select": ",".join(COLUMNS), "$order": "unique_key", "$limit": 100_000,
              "$where": f"created_date >= '{start}' AND created_date < '{end}' AND unique_key like '%7'"}
    for attempt in range(5):
        try:
            r = requests.get(URL, params=params, timeout=600)
            r.raise_for_status()
            # Keep every value as text: the point is to see the data exactly as it arrives.
            frame = pd.read_csv(io.BytesIO(r.content), dtype=str, keep_default_na=False, encoding="utf-8")
            if len(frame) >= 100_000:
                raise RuntimeError(f"month {m} hit the row limit, so rows would be missing")
            return frame
        except (requests.RequestException, pd.errors.ParserError) as err:
            print(f"month {m}: {type(err).__name__}, retrying", flush=True)
            time.sleep(5 * (attempt + 1))
    raise SystemExit(f"month {m} failed five times")


def main() -> None:
    if OUT.exists():
        print("already downloaded:", OUT.name)
        return
    RAW.mkdir(parents=True, exist_ok=True)
    frames = []
    for m in range(1, 13):
        t = time.time()
        frames.append(month(m))
        print(f"month {m:2d}: {len(frames[-1]):6d} rows in {time.time() - t:5.1f}s", flush=True)
    frame = pd.concat(frames, ignore_index=True)
    frame.to_parquet(OUT, index=False)
    print("saved", len(frame), "rows,", round(OUT.stat().st_size / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
