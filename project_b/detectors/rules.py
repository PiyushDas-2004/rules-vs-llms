"""Family (a): declarative rules and schema checks. Lookups come from the reference half only."""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from project_b.detectors.base import Finding, NONE, dates, from_mask, numbers, text

ISO_RE = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}$"
PHONE = re.compile(r"\(?\b\d{3}\)?[-. ]{1,2}\d{3}[-. ]\d{4}\b")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", re.ASCII)  # ASCII, or garbled text sticks to an address
TITLED_NAME = re.compile(r"\b(?:Mr|Mrs|Ms|Dr)\.? [A-Z][a-z]+")
UNFINISHED = re.compile(r"still open|check back later|further investigation is required|not (?:yet )?been (?:assigned|corrected)"
                        r"|is pending|in progress|has been submitted", re.I)
FINISHED = re.compile(r"took action to fix|has been closed|repaired the problem|cleaned the location|collected the requested"
                      r"|no violations were issued|corrected the", re.I)
DUPLICATE = re.compile(r"duplicate|already (?:been )?reported", re.I)  # closed because another request stays open
WAITING = ["Open", "Assigned", "In Progress", "Started", "Pending"]
NULL_LIMIT = 0.20  # one fixed limit for every agency and column: simple, and that is its weakness
WATCHED = ("incident_zip", "descriptor", "latitude", "resolution_description")


def street(b: pd.DataFrame) -> pd.Series:
    """Addresses in one spelling: upper case, single spaces, ST and AVE."""
    s = text(b, "incident_address").str.upper().str.replace(r"\bSTREET\b", "ST", regex=True)
    return s.str.replace(r"\bAVENUE\b", "AVE", regex=True).str.split().str.join(" ")


class Rules:
    name = "rules"

    def __init__(self, ref: pd.DataFrame):
        self.columns = list(ref.columns)
        self.kinds = {c: ref[c].dtype.kind for c in ref}
        t = ref[(ref.incident_zip != "") & ~ref.borough.isin(["", "Unspecified"])].groupby(["incident_zip", "borough"]).size()
        total = t.groupby(level=0).transform("sum")
        # A ZIP may lie in two boroughs (10463 does), so every borough with 1% of its rows is accepted.
        self.zip_ok = set(map("|".join, t[(t / total >= 0.01) & (total >= 3)].index))
        self.zip_known = {z.split("|")[0] for z in self.zip_ok}
        area = t.groupby([t.index.get_level_values(0).str[:3], t.index.get_level_values(1)]).sum()
        self.area_ok = set(map("|".join, area[area / area.groupby(level=0).transform("sum") >= 0.01].index))
        self.area_known = {a.split("|")[0] for a in self.area_ok}
        self.pairs = set((ref.complaint_type.str.lower() + "|" + ref.descriptor.str.lower()).unique())
        official = ref.resolution_description.drop_duplicates()
        self.city_numbers = {re.sub(r"\D", "", m) for s in official for m in PHONE.findall(s)}

    def column_missing(self, b) -> Finding:
        missing, extra = [c for c in self.columns if c not in b], [c for c in b if c not in self.columns]
        return Finding(bool(missing or extra), None, f"expected columns are missing: {missing}; unexpected columns: {extra}")

    def type_change(self, b) -> Finding:
        wrong = [f"{c} should be {self.kinds[c]} but is {b[c].dtype}, for example {b[c].iloc[0]!r}" for c in self.columns
                 if c in b and b[c].dtype.kind != self.kinds[c]]
        return Finding(bool(wrong), None, "; ".join(wrong))

    def date_format_switch(self, b) -> Finding:
        if "created_date" not in b:
            return NONE
        return from_mask(~text(b, "created_date").str.match(ISO_RE), "created_date should look like 2023-07-01T09:30:00.000", b, ("created_date",))

    def swapped_coordinates(self, b) -> Finding:
        return from_mask((numbers(b, "latitude") < 0) & (numbers(b, "longitude") > 0),
                         "latitude and longitude are swapped (latitude should be about 40.7, longitude about -73.9)", b, ("latitude", "longitude"))

    def exact_duplicate(self, b) -> Finding:
        return from_mask(b.duplicated(), "every column equals an earlier row, and unique_key should be unique", b, ("unique_key",))

    def near_duplicate(self, b) -> Finding:
        """Same complaint, descriptor and address within 10 minutes under a different key."""
        k = pd.DataFrame({"c": text(b, "complaint_type"), "d": text(b, "descriptor"), "a": street(b),
                          "key": text(b, "unique_key"), "t": dates(b, "created_date")})
        k = k[(k.a != "") & k.t.notna()].sort_values(["c", "d", "a", "t"], kind="stable")
        same = (k[["c", "d", "a"]] == k[["c", "d", "a"]].shift()).all(axis=1) & (k.key != k.key.shift())
        mask = np.zeros(len(b), bool)
        mask[k.index[same & (k.t - k.t.shift() <= pd.Timedelta(minutes=10))]] = True
        return from_mask(mask, "same complaint and address within 10 minutes of another request", b, ("incident_address", "created_date"))

    def respelled_duplicate(self, b) -> Finding:
        """Near-duplicates whose address is spelled differently from its neighbour's.

        The city standardises addresses, so genuine repeat calls share one spelling. Two
        spellings minutes apart point to a feed fault, and one is enough to alert.
        """
        rows = self.near_duplicate(b).rows
        if not len(rows):
            return NONE
        place = text(b, "complaint_type") + "|" + text(b, "descriptor") + "|" + street(b)
        spellings = text(b, "incident_address").groupby(place).transform("nunique")
        mask = np.zeros(len(b), bool)
        mask[rows] = spellings.iloc[rows].to_numpy() > 1
        return from_mask(mask, "repeat of a nearby request with the address spelled differently; the city normally uses one spelling",
                         b, ("incident_address", "created_date"))

    def null_spike(self, b) -> Finding:
        found = []
        for agency, g in b.groupby(text(b, "agency")):
            if len(g) >= 30:
                for c in WATCHED:
                    share = (g[c].isna() | (g[c].astype(str) == "")).mean() if c in g else 0
                    if share > NULL_LIMIT:
                        found.append(f"{agency}.{c} is {share:.0%} blank; it should be under {NULL_LIMIT:.0%}")
        return Finding(bool(found), None, "; ".join(found))

    def closed_before_created(self, b) -> Finding:
        return from_mask(dates(b, "closed_date") < dates(b, "created_date"), "closed_date should not be before created_date",
                         b, ("created_date", "closed_date"))

    def zip_borough_mismatch(self, b) -> Finding:
        zips, boro = text(b, "incident_zip"), text(b, "borough")
        known, area = zips.isin(self.zip_known), zips.str[:3]
        wrong = known & ~(zips + "|" + boro).isin(self.zip_ok)
        # A ZIP too rare to be in the lookup is judged by its first three digits (112 is always Brooklyn).
        wrong |= ~known & area.isin(self.area_known) & ~(area + "|" + boro).isin(self.area_ok)
        wrong &= ~boro.isin(["", "Unspecified"])
        return from_mask(wrong, "incident_zip should lie in the stated borough, but belongs to another", b, ("incident_zip", "borough"))

    def complaint_descriptor_mismatch(self, b) -> Finding:
        pair = text(b, "complaint_type").str.lower() + "|" + text(b, "descriptor").str.lower()
        return from_mask((text(b, "descriptor") != "") & ~pair.isin(self.pairs), "descriptor never seen with this complaint_type before",
                         b, ("complaint_type", "descriptor"))

    def resolution_contradicts_status(self, b) -> Finding:
        t, status = text(b, "resolution_description"), text(b, "status")
        texts = pd.Series(t.unique())
        known = texts[~texts.str.contains(DUPLICATE)]
        unfinished, finished = t.isin(known[known.str.contains(UNFINISHED)]), t.isin(known[known.str.contains(FINISHED)])
        return from_mask(((status == "Closed") & unfinished) | (status.isin(WAITING) & finished),
                         "resolution_description should agree with status", b, ("status", "resolution_description"))

    def personal_data(self, b) -> Finding:
        def leaks(s: str) -> bool:
            phones = (re.sub(r"\D", "", m) for m in PHONE.findall(s))
            emails = (e.rstrip(".") for e in EMAIL.findall(s))
            return (any(p not in self.city_numbers for p in phones)
                    or any(not e.lower().endswith(".gov") for e in emails) or bool(TITLED_NAME.search(s)))
        t = text(b, "resolution_description")
        # The alert must not repeat what it found, or the alert log becomes the leak.
        return from_mask(t.map({s: leaks(s) for s in t.unique()}),
                         "resolution_description should hold no phone, email or titled name except the city's own (values hidden)")
