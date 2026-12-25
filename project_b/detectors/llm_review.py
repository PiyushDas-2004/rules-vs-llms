"""Family (c): LLM review, with the same interface as Rules and Stats so one scorer judges all three.

Three ways of using it, because the way matters more for cost than the model does:
  * rows    - 40 rows in one prompt, for faults that need no wider context
  * batch   - types, blank shares and a few values per column, for whole-batch faults
  * values  - each distinct text or pair is judged once and the verdict is reused
"""
from __future__ import annotations

import json
from collections import Counter

import numpy as np
import pandas as pd
from pydantic import BaseModel

from common.llm import ask
from project_b.detectors.base import Finding, from_mask, text

MODEL = "gemini-3.1-flash-lite"  # not Project A's model: each model has its own free-tier limit
GROUP = 60  # values judged in one call
SHOW = ["created_date", "closed_date", "unique_key", "agency", "complaint_type", "descriptor", "incident_zip",
        "incident_address", "borough", "latitude", "longitude", "status"]
TYPES = {"i": "integer", "f": "number", "O": "text", "b": "true/false"}


class RowFlag(BaseModel):
    row: int
    problem: str


class RowReview(BaseModel):
    flags: list[RowFlag]


class BatchReview(BaseModel):
    has_problem: bool
    column: str
    explanation: str


class BadItem(BaseModel):
    item: int
    why: str


class ItemReview(BaseModel):
    bad_items: list[BadItem]


ROWS = """You check a feed of New York City 311 service requests before it reaches a dashboard.
Below are {n} rows as CSV; the first column is the row number.

Flag only rows with a clear data fault: created_date in a different format from the others, latitude and
longitude swapped, a row that repeats another exactly, a near-copy of another row (same complaint and place
within minutes), closed_date before created_date, or a ZIP code that is not in the stated borough.
Blank fields, unusual complaints and slow closures are normal. If nothing is wrong, return an empty list.
For a duplicate, flag the later row only. In `problem`, name the column, the value and what it should be.

{rows}"""

BATCH = """You check a feed of New York City 311 service requests before it reaches a dashboard.

A usual batch:
{usual}

This batch:
{now}

Is there a batch-wide fault: a missing or renamed column, a column whose type changed, or a sudden rise in blanks
for one agency? Name the column in `column` (use "AGENCY.column" for a rise in blanks), or "" if nothing is wrong.
In `explanation`, say what is wrong and what is usual."""

WHY = "\nFor each item you list, say why in at most 12 words.\n\n{items}"

STATUS = """Each item is the status of a New York City 311 request and the resolution text attached to it.
List the numbers of the items where the two contradict each other: the status is Closed but the text says work
on this request is unfinished or still to come, or the status is not Closed but the text says it is finished.
Being closed as a duplicate, referred to another agency, or closed with advice to file again is not a contradiction.""" + WHY

PAIR = """Each item is a complaint type and a descriptor from New York City 311 requests. The descriptor should be a
detail of that complaint type. List the numbers of the items where the descriptor clearly belongs to a different
kind of complaint.""" + WHY

PERSONAL = """Each item is a resolution text from a New York City 311 request. List the numbers of the items that contain
personal data about a member of the public: a person's name, a private phone number or a private email address.
City agencies, their hotlines, websites and official email addresses are not personal data.
Never repeat the personal data itself.""" + WHY


def describe(b: pd.DataFrame) -> str:
    """A batch in about a thousand tokens: every column, then the blanks of each larger agency."""
    empty = pd.DataFrame({c: b[c].isna() | (b[c].astype(str) == "") for c in b})
    lines = [f"- {c}: {TYPES.get(b[c].dtype.kind, b[c].dtype)}, {empty[c].mean():.0%} blank, for example "
             + json.dumps([str(v)[:60] for v, _ in Counter(b[c].head(2_000)).most_common(3)], ensure_ascii=False) for c in b]
    agency = text(b, "agency")
    share, rows = empty.groupby(agency).mean().round(2), agency.value_counts()
    blanks = {a: {c: v for c, v in share.loc[a].items() if v > 0} for a in share.index if a and rows[a] >= max(30, 0.01 * len(b))}
    return "\n".join(lines) + "\nShare of blanks by agency: " + json.dumps(blanks)


def status_items(b) -> pd.Series:
    t = text(b, "resolution_description")
    return ("Status: " + text(b, "status") + " | Text: " + t).where(t != "", "")


def pair_items(b) -> pd.Series:
    d = text(b, "descriptor")
    return ("Complaint: " + text(b, "complaint_type") + " | Descriptor: " + d).where(d != "", "")


class LLM:
    name = "llm"

    def __init__(self, ref: pd.DataFrame):
        self.usual = describe(ref)
        self.replies, self.unreadable = [], 0
        self.judged: dict[str, dict[str, str]] = {}  # task -> value -> what is wrong with it, "" if nothing

    def ask(self, task: str, prompt: str, schema):
        reply = ask(task, prompt, schema, model=MODEL)
        self.replies.append(reply)
        answer = reply.parse(schema)
        self.unreadable += answer is None
        return answer

    def groups(self, task: str, prompt: str, schema, items):
        """Send distinct values in groups. Yields (values, answer)."""
        items = sorted(set(items) - {""})
        for s in range(0, len(items), GROUP):
            part = items[s:s + GROUP]
            yield part, self.ask(task, prompt.format(items="\n".join(f"{i}. {t}" for i, t in enumerate(part, 1))), schema)

    def judge(self, task: str, prompt: str, items) -> dict[str, str]:
        """Every value judged so far. A group whose answer is unreadable is left out, not called fine."""
        seen = self.judged.setdefault(task, {})
        for part, answer in self.groups(task, prompt, ItemReview, set(items) - seen.keys()):
            if answer:
                bad = {x.item: x.why or "no reason given" for x in answer.bad_items}
                seen |= {t: bad.get(i, "") for i, t in enumerate(part, 1)}
        return seen

    def _rows(self, b) -> Finding:
        view = b.reindex(columns=SHOW).to_csv(index_label="row", lineterminator="\n")
        answer = self.ask("b_rows", ROWS.format(n=len(b), rows=view), RowReview)
        flags = [f for f in answer.flags if 0 <= f.row < len(b)] if answer else []
        return Finding(bool(flags), np.array(sorted({f.row for f in flags}), dtype=int),
                       "; ".join(f"row {f.row}: {f.problem}" for f in flags[:3]))

    def _batch(self, b) -> Finding:
        answer = self.ask("b_batch", BATCH.format(usual=self.usual, now=describe(b)), BatchReview)
        return Finding(bool(answer and answer.has_problem), None, f"{answer.column}: {answer.explanation}" if answer else "")

    column_missing = type_change = null_spike = _batch
    date_format_switch = swapped_coordinates = exact_duplicate = _rows
    near_duplicate = closed_before_created = zip_borough_mismatch = _rows

    def _values(self, b, items: pd.Series, task: str, prompt: str, show: tuple[str, ...]) -> Finding:
        seen = self.judge(task, prompt, items.unique())
        why = items.map({v: seen.get(v, "") for v in items.unique()})
        reasons = why[why != ""]
        return from_mask(why != "", reasons.iloc[0] if len(reasons) else "", b, show)

    def complaint_descriptor_mismatch(self, b) -> Finding:
        return self._values(b, pair_items(b), "b_pairs", PAIR, ("complaint_type", "descriptor"))

    def resolution_contradicts_status(self, b) -> Finding:
        return self._values(b, status_items(b), "b_status", STATUS, ("status", "resolution_description"))

    def personal_data(self, b) -> Finding:
        return self._values(b, text(b, "resolution_description"), "b_personal", PERSONAL, ())
