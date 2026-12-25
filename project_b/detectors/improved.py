"""Version 2: the checks changed after the unseen-fault test showed where version 1 was blind.

Version 1 (base.py, rules.py, stats.py) is frozen, so its first result can always be re-run. A test
guards that. Each check here replaces a narrow question ("is it swapped?") with the general one
("is it inside the city?"), rather than adding a patch per missed fault.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from project_b.detectors.base import Finding, dates, from_mask, numbers, text
from project_b.detectors.rules import EMAIL, NULL_LIMIT, TITLED_NAME, WATCHED, Rules, street
from project_b.detectors.stats import Stats

BLANK_WORDS = {spelling for w in ("", " ", "-", "n/a", "na", "nan", "none", "null", "tbd", "unknown") for spelling in (w, w.upper(), w.title())}
ANY_PHONE = re.compile(r"(?<!\d)(?:\+?1[ .-]?)?\(?\d{3}\)?[ ./-]{0,2}\d{3}[ ./-]?\d{4}(?!\d)")


def blank(s: pd.Series) -> pd.Series:
    """Empty, or a word that people type when they mean empty."""
    return s.isna() | s.isin(BLANK_WORDS)


def blank_share(b: pd.DataFrame, columns) -> tuple[pd.DataFrame, pd.Series]:
    """Share of blanks per agency (rows) and column, and the number of rows per agency."""
    agency = text(b, "agency")
    return pd.DataFrame({c: blank(b[c]) for c in columns if c in b}).groupby(agency).mean(), agency.value_counts()


def one_letter_off(a: str, b: str) -> bool:
    """One character inserted, dropped or changed turns a into b."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    i = next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return a[i + 1:] == b[i + 1:] or a[i:] == b[i + 1:] or a[i + 1:] == b[i:]


class RulesV2(Rules):
    name = "rules v2"

    def __init__(self, ref: pd.DataFrame):
        super().__init__(ref)
        self.filled = [c for c in ref if blank(ref[c]).mean() < 0.5]
        self.values = {c: set(ref[c].str.lower()) for c in ref if ref[c].dtype == object and ref[c].nunique() <= 300}
        self.box = ref[["latitude", "longitude"]].agg(["min", "max"])
        self.city_numbers = {self._digits(m) for s in ref.resolution_description.unique() for m in ANY_PHONE.findall(s)}

    @staticmethod
    def _digits(phone: str) -> str:
        return re.sub(r"\D", "", phone)[-10:]

    def column_missing(self, b) -> Finding:
        f = super().column_missing(b)
        empty = [c for c in self.filled if c in b and blank(b[c].head(50)).all() and blank(b[c]).all()]
        parts = [f.message] * f.alert + [f"normally filled columns are completely empty: {empty}"] * bool(empty)
        return Finding(bool(parts), None, "; ".join(parts))

    def type_change(self, b) -> Finding:
        """A new type, or a column of familiar words that now holds mostly unfamiliar ones."""
        words = {"O": "text", "i": "a whole number", "f": "a number"}
        parts = [f"{c} should be {words[self.kinds[c]]} but is {words.get(b[c].dtype.kind, b[c].dtype)}, for example {b[c].iloc[0]!s}"
                 for c in self.columns if c in b and b[c].dtype.kind != self.kinds[c]]
        for c, usual in self.values.items():
            n = text(b, c).value_counts() if c in b else pd.Series(dtype=int)
            new = n[[v.lower() not in usual for v in n.index]]
            if new.sum() > 0.2 * len(b):
                parts.append(f"{new.sum() / len(b):.0%} of {c} holds values never seen there, for example {new.index[0]!r}; normally under 20%")
        return Finding(bool(parts), None, "; ".join(parts))

    def date_format_switch(self, b) -> Finding:
        f = super().date_format_switch(b)
        if f.alert or "created_date" not in b:
            return f
        t = dates(b, "created_date")
        return from_mask((t - t.median()).abs() > pd.Timedelta(days=7),
                         "created_date should be within a week of the rest of the batch (day and month mixed up?)", b, ("created_date",))

    def swapped_coordinates(self, b) -> Finding:
        lat, lon, edge = numbers(b, "latitude"), numbers(b, "longitude"), 0.05
        outside = ~(lat.between(self.box.latitude["min"] - edge, self.box.latitude["max"] + edge)
                    & lon.between(self.box.longitude["min"] - edge, self.box.longitude["max"] + edge))
        return from_mask(outside & lat.notna() & lon.notna(), "latitude and longitude should lie inside New York City (about 40.7, -73.9); "
                         "swapped, missing a minus sign or in another unit", b, ("latitude", "longitude"))

    def exact_duplicate(self, b) -> Finding:
        if "unique_key" not in b:
            return super().exact_duplicate(b)
        return from_mask(b.unique_key.duplicated(), "unique_key should be unique, but an earlier row has the same one", b, ("unique_key",))

    def address_typo(self, b) -> Finding:
        """Near-duplicates whose address differs by one character. A few are genuine neighbours."""
        k = pd.DataFrame({"kind": text(b, "complaint_type") + "|" + text(b, "descriptor"), "place": street(b), "t": dates(b, "created_date")})
        k = k[(k.place != "") & k.t.notna()].sort_values(["kind", "t"], kind="stable")
        kind, place, t, limit = k.kind.to_numpy(), k.place.to_numpy(), k.t.to_numpy(), np.timedelta64(10, "m")
        mask = np.zeros(len(b), bool)
        for i in range(len(k)):
            j = i - 1
            while j >= 0 and kind[j] == kind[i] and t[i] - t[j] <= limit and not mask[k.index[i]]:
                mask[k.index[i]] = one_letter_off(place[i], place[j])
                j -= 1
        return from_mask(mask, "same complaint within 10 minutes at an address one character off", b, ("incident_address", "created_date"))

    def closed_before_created(self, b) -> Finding:
        opened, closed, now = dates(b, "created_date"), dates(b, "closed_date"), pd.Timestamp.now()
        return from_mask((closed < opened) | (opened > now) | (closed > now),
                         "closed_date should not be before created_date, and neither should be in the future", b, ("created_date", "closed_date"))

    def zip_borough_mismatch(self, b) -> Finding:
        zips, boro = text(b, "incident_zip"), text(b, "borough")
        foreign = (zips != "") & ~zips.str[:3].isin(self.area_known) & ~boro.isin(["", "Unspecified"])
        f = super().zip_borough_mismatch(b)
        foreign.iloc[f.rows] = True
        return from_mask(foreign, "incident_zip should lie in the stated borough, but belongs to another or is not a city ZIP", b, ("incident_zip", "borough"))

    def null_spike(self, b) -> Finding:
        share, rows = blank_share(b, WATCHED)
        found = [f"{a}.{c} is {v:.0%} blank; it should be under {NULL_LIMIT:.0%}" for (a, c), v in share.stack().items()
                 if rows[a] >= 30 and v > NULL_LIMIT]
        return Finding(bool(found), None, "; ".join(found))

    def private_parts(self, s: str) -> list[str]:
        """Titled names, and phone numbers and email addresses that are not the city's own."""
        phones = [p for p in ANY_PHONE.findall(s) if self._digits(p) not in self.city_numbers]
        return phones + [e for e in EMAIL.findall(s) if not e.rstrip(".").lower().endswith(".gov")] + TITLED_NAME.findall(s)

    def personal_data(self, b) -> Finding:
        t = text(b, "resolution_description")
        leaks = {s: bool(self.private_parts(s)) for s in t.unique()}
        return from_mask(t.map(leaks), "resolution_description should hold no phone, email or titled name except the city's own (values hidden)")


class StatsV2(Stats):
    name = "stats v2"

    def __init__(self, ref: pd.DataFrame):
        super().__init__(ref)
        self.usual_blank, _ = blank_share(ref, ref.columns)

    def null_spike(self, b) -> Finding:
        """Every column of every agency against its own usual share, not only four chosen columns."""
        share, rows = blank_share(b, self.usual_blank.columns)
        found = []
        for (a, c), v in share.stack().items():
            if rows[a] < 30 or a not in self.usual_blank.index:
                continue
            usual = min(max(self.usual_blank.at[a, c], 0.005), 0.995)
            if v - usual > 0.08 and (v - usual) / (usual * (1 - usual) / rows[a]) ** 0.5 > 6:
                found.append(f"{a}.{c} is {v:.0%} blank, usually {usual:.1%}")
        return Finding(bool(found), None, "; ".join(found))
