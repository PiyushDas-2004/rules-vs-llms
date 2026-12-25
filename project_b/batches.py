"""Load the sample, set aside rows with known faults, and cut it into batches.

Reference half (Jan-Jun): the detectors learn lookups, baselines and models from this only.
Test half (Jul-Dec): the clean and corrupted batches come from here.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from common.results import load as load_result

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "project_b" / "data" / "raw" / "nyc311_2023_sample.parquet"
BATCH = 2_000
ISO = "%Y-%m-%dT%H:%M:%S.000"
TEXT = ["created_date", "closed_date", "agency", "agency_name", "complaint_type", "descriptor", "location_type",
        "incident_zip", "incident_address", "city", "status", "resolution_description",
        "resolution_action_updated_date", "community_board", "borough", "open_data_channel_type"]

# Real incidents: our statistics flagged them in the sample and the city's full data confirmed them
# (blanks_by_day_and_agency in profile_full.py). (column, first day, last day, agencies or None for all)
INCIDENTS = [("incident_zip", "2023-09-15", "2023-09-15", None),
             ("resolution_description", "2023-09-28", "2023-10-06", ["HPD", "DEP", "DOB"]),
             ("resolution_description", "2023-11-23", "2023-12-31", ["EDC"])]
# Real contradictions between status and text, found by the rule and read one by one.
STILL_OPEN, REPAIRED = "The following complaint conditions are still open", "inspected this complaint and repaired the problem"


@lru_cache
def load() -> pd.DataFrame:
    """The sample as a feed would deliver it: ids and coordinates numeric, the rest text."""
    d = pd.read_parquet(SAMPLE)
    d["unique_key"] = d["unique_key"].astype("int64")
    for c in ("latitude", "longitude"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    for c in TEXT:
        d[c] = d[c].astype(object)
    return d.sort_values(["created_date", "unique_key"], kind="stable").reset_index(drop=True)


@lru_cache
def zip_boroughs() -> dict[str, set[str]]:
    """The borough or boroughs each ZIP really lies in, from NYC's own count of all 3.2 million rows.

    Two ZIPs cross a borough line: 10463 (Marble Hill belongs to Manhattan) and 11370 (Rikers Island
    belongs to the Bronx). A pairing below 1 in 1,000 is treated as a mistake.
    """
    t = pd.DataFrame(load_result("b_profile_full")["zip_by_borough"]["rows"]).query("borough != 'Unspecified'")
    t = t.assign(n=t.n.astype(int))
    t = t[t.n / t.groupby("incident_zip").n.transform("sum") >= 0.001]
    return t.groupby("incident_zip").borough.agg(set).to_dict()


def wrong_borough(d: pd.DataFrame) -> pd.Series:
    lies_in = zip_boroughs()
    return pd.Series([z in lies_in and boro not in ("", "Unspecified") and boro not in lies_in[z]
                      for z, boro in zip(d.incident_zip, d.borough)], index=d.index)


def known_faults(d: pd.DataFrame) -> pd.Series:
    """Rows that already carry one of the problems we inject, so "clean" really means clean.

    Unusual descriptors and new kinds of contradiction cannot be removed this way, because no ground
    truth exists. Alerts on those in clean batches are reported as they are.
    """
    created, closed = pd.to_datetime(d.created_date), pd.to_datetime(d.closed_date, errors="coerce")
    repeat = d.duplicated(["created_date", "complaint_type", "descriptor", "incident_address"], keep=False)
    contradiction = (((d.status == "Closed") & d.resolution_description.str.startswith(STILL_OPEN))
                     | ((d.status == "Pending") & d.resolution_description.str.contains(REPAIRED, regex=False)))
    day, outage = d.created_date.str[:10], pd.Series(False, index=d.index)
    for column, first, last, agencies in INCIDENTS:
        outage |= (d[column] == "") & (day >= first) & (day <= last) & (d.agency.isin(agencies) if agencies else True)
    no_date = (d.status == "Closed") & (d.closed_date == "")  # most Homeless Services requests since late June
    return ((closed < created) | no_date | wrong_borough(d) | (repeat & (d.incident_address != ""))
            | d.unique_key.duplicated(keep=False) | contradiction | outage)


@lru_cache
def split() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """(reference, clean test pool, raw test rows)"""
    d = load()
    first_half = d.created_date < "2023-07-01"
    faults = known_faults(d)
    return (d[first_half].reset_index(drop=True), d[~first_half & ~faults].reset_index(drop=True),
            d[~first_half].reset_index(drop=True))


def batch(pool: pd.DataFrame, i: int, size: int = BATCH) -> pd.DataFrame:
    """The i-th run of consecutive rows, wrapping round if i is past the end."""
    count = len(pool) // size
    start = (i % count) * size
    return pool.iloc[start:start + size].reset_index(drop=True).copy()


def spread(pool: pd.DataFrame, n: int, size: int = BATCH):
    """n batches spread evenly over the pool, so every month is represented."""
    step = len(pool) // size // n
    return (batch(pool, i * step, size) for i in range(n))


def rng_for(kind: str, i: int) -> np.random.Generator:
    return np.random.default_rng([311, sum(map(ord, kind)), i])
