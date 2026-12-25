"""Corruption injector: add one of 12 problems to a clean batch at a chosen rate.

    corrupted, truth = inject(batch, "swapped_coordinates", rate=0.02, rng=rng)

truth.rows holds the positions of the damaged rows, or None when the whole batch is affected.
Phone numbers use the 555-01xx range and emails use example.com, so no real person appears.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from project_b.batches import ISO, load, zip_boroughs

KINDS = ["column_missing", "type_change", "date_format_switch", "swapped_coordinates", "exact_duplicate",
         "near_duplicate", "null_spike", "closed_before_created", "zip_borough_mismatch",
         "complaint_descriptor_mismatch", "resolution_contradicts_status", "personal_data"]
BATCH_LEVEL = {"column_missing", "type_change", "null_spike"}


@dataclass
class Truth:
    kind: str
    rows: np.ndarray | None
    detail: dict = field(default_factory=dict)


def _pick(mask, rate: float, rng) -> np.ndarray:
    """Choose rate x batch size rows from those the problem can apply to."""
    where = np.flatnonzero(np.asarray(mask))
    n = min(len(where), max(1, round(rate * len(mask))))
    return np.sort(rng.choice(where, n, replace=False))


def column_missing(b, rate, rng):
    renames = {"incident_zip": "zip_code", "closed_date": "date_closed", "latitude": "lat",
               "complaint_type": "ComplaintType", "borough": "boro", "resolution_description": "resolution"}
    col = str(rng.choice(list(renames)))
    if rng.random() < 0.5:
        return b.rename(columns={col: renames[col]}), None, {"column": col, "how": "renamed", "to": renames[col]}
    return b.drop(columns=col), None, {"column": col, "how": "dropped"}


def type_change(b, rate, rng):
    col = str(rng.choice(["latitude", "longitude", "unique_key", "incident_zip"]))
    if col == "incident_zip":  # the classic spreadsheet accident: ZIP codes turn into numbers
        b[col] = pd.to_numeric(b[col], errors="coerce")
    else:
        b[col] = b[col].astype(str).astype(object)
    return b, None, {"column": col, "now": str(b[col].dtype)}


def date_format_switch(b, rate, rng):
    start = int(len(b) * rng.uniform(0.3, 0.8))
    fmt = str(rng.choice(["%m/%d/%Y %I:%M:%S %p", "%d/%m/%Y %H:%M", "%Y%m%d%H%M%S"]))
    rows = np.arange(start, len(b))
    b.loc[rows, "created_date"] = pd.to_datetime(b.loc[rows, "created_date"]).dt.strftime(fmt).astype(object)
    return b, rows, {"format": fmt}


def swapped_coordinates(b, rate, rng):
    rows = _pick(b.latitude.notna(), rate, rng)
    b.loc[rows, ["latitude", "longitude"]] = b.loc[rows, ["longitude", "latitude"]].to_numpy()
    return b, rows, {}


def _insert(b, copies, rng):
    """Mix copies into the batch and report where they landed."""
    both = pd.concat([b.assign(_copy=False), copies.assign(_copy=True)], ignore_index=True)
    both = both.iloc[rng.permutation(len(both))].reset_index(drop=True)
    return both.drop(columns="_copy"), np.flatnonzero(both["_copy"])


def exact_duplicate(b, rate, rng):
    out, _ = _insert(b, b.loc[_pick(np.ones(len(b), bool), rate, rng)], rng)
    # A copy cannot be told from its original, so the later of the two counts as the duplicate.
    return out, np.flatnonzero(out.duplicated()), {}


def near_duplicate(b, rate, rng):
    copies = b.loc[_pick(b.incident_address != "", rate, rng)].copy()
    copies["unique_key"] += rng.integers(1, 60, len(copies))
    shift = pd.to_timedelta(rng.integers(5, 420, len(copies)), unit="s")
    copies["created_date"] = (pd.to_datetime(copies.created_date) + shift).dt.strftime(ISO).astype(object)
    edits = [lambda s: s, lambda s: s.replace("STREET", "ST").replace("AVENUE", "AVE"), str.title, lambda s: s + " "]
    copies["incident_address"] = [edits[rng.integers(len(edits))](s) for s in copies.incident_address]
    out, rows = _insert(b, copies, rng)
    return out, rows, {}


def null_spike(b, rate, rng):
    sizes = b.agency.value_counts()
    agency = str(rng.choice(sizes.index[sizes >= 60]))
    filled = [c for c in ("incident_zip", "descriptor", "latitude", "resolution_description")
              if (b.loc[b.agency == agency, c].replace("", np.nan).notna()).mean() > 0.8]
    col = str(rng.choice(filled))
    rows = np.flatnonzero(b.agency == agency)
    rows = np.sort(rng.choice(rows, int(len(rows) * rng.uniform(0.15, 0.5)), replace=False))
    b.loc[rows, col] = np.nan if col == "latitude" else ""
    return b, None, {"agency": agency, "column": col, "share": round(len(rows) / sizes[agency], 2)}


def closed_before_created(b, rate, rng):
    rows = _pick(b.closed_date != "", rate, rng)
    back = pd.to_timedelta(rng.integers(60, 72 * 3600, len(rows)), unit="s")
    b.loc[rows, "closed_date"] = (pd.to_datetime(b.loc[rows, "created_date"]) - back).dt.strftime(ISO).astype(object)
    return b, rows, {}


def zip_borough_mismatch(b, rate, rng):
    lies_in = zip_boroughs()
    elsewhere = {boro: sorted(z for z, where in lies_in.items() if boro not in where) for boro in b.borough.unique()}
    rows = _pick(b.incident_zip.isin(lies_in) & (b.borough != "Unspecified"), rate, rng)
    b.loc[rows, "incident_zip"] = [str(rng.choice(elsewhere[boro])) for boro in b.loc[rows, "borough"]]
    return b, rows, {}


def complaint_descriptor_mismatch(b, rate, rng):
    pairs = load()[["complaint_type", "descriptor"]].apply(lambda s: s.str.lower()).drop_duplicates()
    known = set(map(tuple, pairs.to_numpy()))
    pool = b.descriptor[b.descriptor != ""].unique()
    rows = _pick(b.descriptor != "", rate, rng)
    for r in rows:
        while True:
            other = str(rng.choice(pool))
            if (b.at[r, "complaint_type"].lower(), other.lower()) not in known:
                break
        b.at[r, "descriptor"] = other
    return b, rows, {}


# Half of these occur in the real data and half are new wordings, so a lookup alone is not enough.
UNFINISHED = [
    "Your Service Request has been submitted to the Department of Buildings.  Please check back later for status.",
    "The following complaint conditions are still open. HPD may attempt to contact you to verify the correction of the condition or may conduct an inspection.",
    "The Department of Environmental Protection has inspected your complaint and determined that further investigation is required.",
    "An inspector has not yet been assigned. We expect to visit within ten business days.",
    "Work at this location is ongoing and the condition has not been corrected.",
    "Crews were unable to finish the repair today and are due to return next week.",
]
FINISHED = [
    "The Police Department responded to the complaint and took action to fix the condition.",
    "The Department of Sanitation cleaned the location.",
    "The Department of Transportation inspected this complaint and repaired the problem.",
    "The pothole was filled and no further work is planned.",
    "The leak was fixed and the matter is now settled.",
    "Everything asked for was picked up this morning, so nothing remains to be done.",
]


def resolution_contradicts_status(b, rate, rng):
    rows = _pick(b.status == "Closed", rate, rng)
    for r in rows:
        if rng.random() < 0.5:
            b.at[r, "resolution_description"] = str(rng.choice(UNFINISHED))
        else:
            b.at[r, "status"] = str(rng.choice(["Open", "Assigned", "In Progress"]))
            b.at[r, "closed_date"] = ""
            b.at[r, "resolution_description"] = str(rng.choice(FINISHED))
    return b, rows, {}


FIRST = ["Maria", "Wei", "Priya", "Jamal", "Olga", "Hector", "Aisha", "Tom", "Noor", "Grace"]
LAST = ["Ramirez", "Chen", "Patel", "Williams", "Petrova", "Diaz", "Khan", "Murphy", "Hassan", "Okafor"]


def personal_data(b, rate, rng):
    rows = _pick(b.resolution_description != "", rate, rng)
    kinds = []
    for r in rows:
        first, last = str(rng.choice(FIRST)), str(rng.choice(LAST))
        phone = f"{rng.choice([212, 347, 718, 917])}-555-01{rng.integers(0, 100):02d}"
        kind = str(rng.choice(["phone", "email", "name"]))
        note = {"phone": [f"Call back at {phone}.", f"Tenant can be reached on {phone.replace('-', ' ')}.",
                          f"Contact number ({phone[:3]}) {phone[4:]}."],
                "email": [f"Send photos to {first.lower()}.{last.lower()}@example.com.",
                          f"Replied by email: {first.lower()}{rng.integers(10, 99)}@example.com."],
                "name": [f"Spoke with {first} {last} on the third floor.", f"Complaint made by neighbor {first} {last}.",
                         f"{first} {last} said the noise starts at 2 am."]}[kind]
        b.at[r, "resolution_description"] += " " + str(rng.choice(note))
        kinds.append(kind)
    return b, rows, {"kinds": kinds}


def inject(b: pd.DataFrame, kind: str, rate: float, rng: np.random.Generator) -> tuple[pd.DataFrame, Truth]:
    out, rows, detail = globals()[kind](b.copy(), rate, rng)
    return out, Truth(kind, rows, detail)
