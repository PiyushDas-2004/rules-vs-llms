"""Family (b): statistical and machine-learning detectors, fitted on the reference half only."""
from __future__ import annotations

import re

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.feature_extraction.text import HashingVectorizer, TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from project_b.detectors.base import Finding, NONE, dates, from_mask, numbers, text
from project_b.detectors.rules import WAITING, WATCHED

WORD = re.compile(r"[A-Za-z']+|\d+")


def shape_of(s: pd.Series) -> pd.Series:
    return s.str.replace(r"\d", "9", regex=True).str.replace(r"[A-Za-z]", "a", regex=True)


def profile(s: pd.Series) -> np.ndarray:
    """What a column looks like: blank share, length, share of digits, share of letters."""
    t = s.fillna("").astype(str).head(2_000)
    joined = "".join(t)
    size = max(1, len(joined))
    return np.array([(t == "").mean(), np.log1p(t.str.len().mean()), sum(c.isdigit() for c in joined) / size,
                     sum(c.isalpha() for c in joined) / size])


class Stats:
    name = "stats"

    def __init__(self, ref: pd.DataFrame):
        parts = [ref.iloc[i:i + 2_000] for i in range(0, len(ref) - 2_000, 4_000)]
        self.profiles, self.spread = {}, {}
        for c in ref:
            p = np.array([profile(x[c]) for x in parts])
            self.profiles[c], self.spread[c] = p.mean(axis=0), p.std(axis=0) + 0.01
        self.date_shapes = set(shape_of(ref.created_date).value_counts(normalize=True).loc[lambda v: v > 0.001].index)
        self.lat, self.lon = (ref.latitude.median(), ref.latitude.std()), (ref.longitude.median(), ref.longitude.std())
        self.null_rate = {(a, c): float((g[c].isna() | (g[c].astype(str) == "")).mean())
                          for a, g in ref.groupby("agency") for c in WATCHED}
        self.forest = IsolationForest(n_estimators=60, max_samples=2_048, random_state=311)
        x = self._features(ref)
        self.forest.fit(x.sample(40_000, random_state=311))
        self.forest_cut = np.quantile(self.forest.score_samples(x.sample(40_000, random_state=312)), 0.001)
        hours = self._hours(ref).dropna()
        self.hours_low = float(hours.quantile(0.005))  # shorter than 199 in 200 requests
        zips = ref[ref.latitude.notna() & (ref.incident_zip != "")].groupby("incident_zip")
        self.zip_centre = zips[["latitude", "longitude"]].median()[zips.size() >= 20]
        comp, desc = ref.complaint_type.str.lower(), ref.descriptor.str.lower()
        self.pairs, self.comp_n, self.desc_n = (comp + "|" + desc).value_counts(), comp.value_counts(), desc.value_counts()
        # One row per distinct (status, text): 600 texts carry the same signal as 150,000 rows.
        u = ref[ref.resolution_description != ""].drop_duplicates(["status", "resolution_description"])
        u = u[u.status != "Unspecified"]
        self.words = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
        self.status_model = LogisticRegression(class_weight="balanced", alpha=0.1, max_iter=2_000)
        self.status_model.fit(self.words.fit_transform(u.resolution_description), u.status == "Closed")
        self.vocabulary = {w for s in ref.resolution_description.unique() for w in WORD.findall(s)}
        self.near = HashingVectorizer(analyzer="char_wb", ngram_range=(3, 3), n_features=2 ** 16, alternate_sign=False)

    @staticmethod
    def _hours(b) -> pd.Series:
        return (dates(b, "closed_date") - dates(b, "created_date")).dt.total_seconds() / 3600

    def _features(self, b) -> pd.DataFrame:
        hours = self._hours(b)
        return pd.DataFrame({"signed_log_hours": (np.sign(hours) * np.log1p(hours.abs())).fillna(0),
                             "hour": dates(b, "created_date").dt.hour.fillna(12),
                             "lat": numbers(b, "latitude").fillna(40.7), "lon": numbers(b, "longitude").fillna(-73.9)})

    def _drift(self, b) -> dict[str, float]:
        return {c: float(np.abs((profile(b[c]) - self.profiles[c]) / self.spread[c]).max()) if c in b else np.inf
                for c in self.profiles}

    def column_missing(self, b) -> Finding:
        gone = [c for c in self.profiles if c not in b]
        notes = []
        for c in gone:  # which newcomer looks most like the lost column?
            new = {n: float(np.abs((profile(b[n]) - self.profiles[c]) / self.spread[c]).max()) for n in b if n not in self.profiles}
            best = min(new, key=new.get, default=None)
            notes.append(f"{c} is gone; {best} looks like its usual content" if best and new[best] < 15 else f"{c} is gone with no lookalike")
        return Finding(bool(gone), None, "; ".join(notes))

    def type_change(self, b) -> Finding:
        moved = {c: d for c, d in self._drift(b).items() if c in b and c in ("latitude", "longitude", "unique_key", "incident_zip") and d > 15}
        return Finding(bool(moved), None, "; ".join(f"{c} no longer looks as it usually does (drift {d:.0f}), for example {b[c].iloc[0]!r}" for c, d in moved.items()))

    def date_format_switch(self, b) -> Finding:
        if "created_date" not in b:
            return NONE
        return from_mask(~shape_of(text(b, "created_date")).isin(self.date_shapes), "created_date has a character pattern not seen before", b, ("created_date",))

    def swapped_coordinates(self, b) -> Finding:
        z = np.maximum(((numbers(b, "latitude") - self.lat[0]) / self.lat[1]).abs(), ((numbers(b, "longitude") - self.lon[0]) / self.lon[1]).abs())
        return from_mask(z > 10, "coordinates are more than 10 standard deviations from normal", b, ("latitude", "longitude"))

    def _similar(self, b, exact: bool) -> np.ndarray:
        """Character-trigram similarity inside each complaint type, by hashed cosine."""
        cols = ["incident_address", "descriptor", "city", "location_type"]
        body = text(b, cols[0]).str.lower().str.replace("street", "st").str.replace("avenue", "ave")
        for c in cols[1:]:
            body = body + " | " + text(b, c).str.lower()
        t, key, has = dates(b, "created_date"), text(b, "unique_key").to_numpy(), (text(b, "incident_address") != "").to_numpy()
        secs = (t - pd.Timestamp("2023-01-01")).dt.total_seconds().to_numpy()
        mask = np.zeros(len(b), bool)
        for _, idx in b.groupby(text(b, "complaint_type")).indices.items():
            if len(idx) < 2:
                continue
            v = self.near.transform(body.iloc[idx])
            sim = (v @ v.T).tocoo()
            ok = (sim.row > sim.col) & (sim.data > 0.93)
            i, j = idx[sim.row[ok]], idx[sim.col[ok]]
            close = np.abs(secs[i] - secs[j]) <= (0 if exact else 1_800)
            pick = close & ((key[i] == key[j]) if exact else ((key[i] != key[j]) & has[i] & has[j]))
            mask[np.where(secs[i[pick]] >= secs[j[pick]], i[pick], j[pick])] = True
        return mask

    def exact_duplicate(self, b) -> Finding:
        return from_mask(self._similar(b, True), "text similarity above 0.93 with the same key and time", b, ("unique_key",))

    def near_duplicate(self, b) -> Finding:
        return from_mask(self._similar(b, False), "text similarity above 0.93 within 30 minutes of another request", b, ("incident_address", "created_date"))

    def null_spike(self, b) -> Finding:
        found = []
        for agency, g in b.groupby(text(b, "agency")):
            n = len(g)
            for c in WATCHED:
                if n < 30 or c not in g or (agency, c) not in self.null_rate:
                    continue
                usual = min(max(self.null_rate[agency, c], 0.005), 0.995)
                share = float((g[c].isna() | (g[c].astype(str) == "")).mean())
                z = (share - usual) / np.sqrt(usual * (1 - usual) / n)
                if z > 6 and share - usual > 0.08:
                    found.append(f"{agency}.{c} is {share:.0%} blank, usually {usual:.1%}")
        return Finding(bool(found), None, "; ".join(found))

    def closed_before_created(self, b) -> Finding:
        return from_mask(self._hours(b) < self.hours_low, f"time from created_date to closed_date is unusually short (normal: over {self.hours_low:.2f} hours)",
                         b, ("created_date", "closed_date"))

    def odd_row_forest(self, b) -> Finding:
        """Also tried for the same problem: a general anomaly model. Odd rows are mostly not wrong rows."""
        return from_mask(self.forest.score_samples(self._features(b)) < self.forest_cut, "unusual mix of duration, hour and place")

    def zip_borough_mismatch(self, b) -> Finding:
        centre = self.zip_centre.reindex(text(b, "incident_zip"))
        dy = (numbers(b, "latitude").to_numpy() - centre.latitude.to_numpy()) * 111.0
        dx = (numbers(b, "longitude").to_numpy() - centre.longitude.to_numpy()) * 84.3
        km = np.hypot(dx, dy)
        return from_mask((km > 5) & (km < 200), "location is over 5 km from the usual centre of its incident_zip", b, ("incident_zip", "latitude", "longitude"))

    def complaint_descriptor_mismatch(self, b) -> Finding:
        c, d = text(b, "complaint_type").str.lower(), text(b, "descriptor").str.lower()
        seen, expected = (c + "|" + d).map(self.pairs).fillna(0), c.map(self.comp_n).fillna(0)
        # Flag only when both halves are familiar and just the pairing is not. A new descriptor is not an error.
        return from_mask((d != "") & (seen == 0) & (expected >= 20) & (d.map(self.desc_n).fillna(0) >= 5),
                         "complaint_type and descriptor are both common, but normally never together", b, ("complaint_type", "descriptor"))

    def resolution_contradicts_status(self, b) -> Finding:
        t, status = text(b, "resolution_description"), text(b, "status")
        u = t.unique()
        p = pd.Series(self.status_model.predict_proba(self.words.transform(u))[:, 1], index=u)
        closed_p = t.map(p)
        waiting = status.isin(WAITING)
        return from_mask((t != "") & (((status == "Closed") & (closed_p < 0.15)) | (waiting & (closed_p > 0.85))),
                         "resolution_description is worded as normal for the opposite status", b, ("status", "resolution_description"))

    def personal_data(self, b) -> Finding:
        t = text(b, "resolution_description")
        new = {s: sum(w not in self.vocabulary and (w[0].isupper() or w.isdigit()) for w in WORD.findall(s)) for s in t.unique()}
        return from_mask(t.map(new) >= 2, "resolution_description has names or numbers never seen in it before (values hidden)")
