"""Measure the detectors on every problem type: detection, false alarms, speed, cost and clarity.

`score` treats all three families alike. This file runs it for rules and statistics; evaluate_llm.py
runs it for the LLM.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass

import numpy as np
import pandas as pd

from common.results import cpu_usd, save, wilson
from project_b.batches import rng_for, split, spread
from project_b.injector import KINDS, inject

CAUGHT = 0.25  # an alert has to point at a quarter of the damaged rows; hitting one by luck does not count


@dataclass(frozen=True)
class Plan:
    """How many damaged and clean batches a detector is tested on, and how large they are."""
    bad: int
    clean: int
    rate: float = 0.02
    size: int = 2_000


LOCAL = Plan(bad=40, clean=80)

# The columns an alert has to name before a reader knows where to look.
ABOUT = {"date_format_switch": ["created_date"], "swapped_coordinates": ["latitude", "longitude"], "exact_duplicate": ["unique_key"],
         "near_duplicate": ["incident_address", "created_date"], "closed_before_created": ["closed_date", "created_date"],
         "zip_borough_mismatch": ["incident_zip", "borough"], "complaint_descriptor_mismatch": ["complaint_type", "descriptor"],
         "resolution_contradicts_status": ["resolution_description", "status"], "personal_data": ["resolution_description"]}


def named(truth, message: str) -> bool:
    """A whole-batch alert counts only if it names the damaged column (and agency)."""
    where = truth.detail["column"]
    return (f"{truth.detail['agency']}.{where}" if "agency" in truth.detail else where) in message


def is_caught(f, truth) -> bool:
    if truth.rows is None:
        return bool(f.alert and named(truth, f.message))
    return bool(f.alert and f.rows is not None and np.isin(truth.rows, f.rows).mean() >= CAUGHT)


def clarity(kind: str, truth, message: str, b: pd.DataFrame) -> int:
    """How well an alert explains itself, 0 to 3: names the column, shows real evidence, says what is normal.

    Evidence means a value from a damaged row (or the share, type or new name for whole-batch faults).
    For personal data, saying that the value is hidden counts, because repeating it would leak it.
    """
    plain = lambda s: str(s).lower().replace("_", " ")
    m = plain(message)
    columns = [truth.detail["column"]] if truth.rows is None else ABOUT[kind]
    if truth.rows is None:
        evidence = bool(re.search(r"\d+%|for example|looks like", m)) or plain(truth.detail.get("to", "\0")) in m
    else:
        values = {plain(b[c].iloc[r])[:40] for c in columns if c in b for r in truth.rows} - {"", "nan"}
        evidence = "hidden" in m or any(v in m for v in values if len(v) > 3)
    return any(plain(c) in m for c in columns) + evidence + bool(re.search(r"should|usual|normal|expected", m))


def score(det, kind: str, pool: pd.DataFrame, plan: Plan, check: str | None = None) -> dict:
    look = getattr(det, check or kind)
    caught, recall, precision, clear, example = 0, [], [], [], ""
    for i, whole in enumerate(spread(pool, plan.bad, plan.size)):
        b, truth = inject(whole, kind, plan.rate, rng_for(kind, i))
        f = look(b)
        if truth.rows is not None:
            flagged, real = set(f.rows if f.rows is not None else []), set(truth.rows)
            recall.append(len(flagged & real) / len(real))
            precision.append(len(flagged & real) / len(flagged) if flagged else np.nan)
        if is_caught(f, truth):
            caught += 1
            clear.append(clarity(kind, truth, f.message, b))
            example = example or f.message
    findings = [look(b) for b in spread(pool, plan.clean, plan.size)]
    alerts = sum(f.alert for f in findings)
    return {"bad_batches": plan.bad, "batch_detection": caught / plan.bad, "batch_detection_95": wilson(caught, plan.bad),
            "row_recall": float(np.mean(recall)) if recall else None,
            "row_precision": float(np.nanmean(precision)) if recall and not np.all(np.isnan(precision)) else None,
            "clean_batches": plan.clean, "false_alarm_batches": alerts / plan.clean, "false_alarm_batches_95": wilson(alerts, plan.clean),
            "false_alarm_rows": sum(len(f.rows) for f in findings if f.rows is not None) / (plan.clean * plan.size) if recall else None,
            "clarity": float(np.mean(clear)) if clear else None, "example_alert": example}


def rows_per_second(look, pool: pd.DataFrame, batches: int = 25) -> int:
    ready = list(spread(pool, batches))
    start = time.perf_counter()
    for b in ready:
        look(b)
    return round(sum(map(len, ready)) / (time.perf_counter() - start))


def main() -> None:
    from project_b.detectors.improved import RulesV2, StatsV2

    ref, clean, raw = split()
    out = {"rows_per_batch": LOCAL.size, "injected_rate": LOCAL.rate}
    for family, det in (("rules", RulesV2(ref)), ("stats", StatsV2(ref))):
        out[family] = {}
        for kind in KINDS:
            look, row = getattr(det, kind), score(det, kind, clean, LOCAL)
            speed = rows_per_second(look, clean)
            out[family][kind] = row | {"alert_rate_on_raw_batches": float(np.mean([look(b).alert for b in spread(raw, LOCAL.clean)])),
                                       "rows_per_second": speed, "usd_per_million_rows": cpu_usd(1e6 / speed)}
    # Also tried for closed_before_created: a general anomaly model. Odd rows are mostly not wrong rows.
    out["isolation_forest"] = score(det, "closed_before_created", clean, LOCAL, "odd_row_forest")
    save("b_detectors", out)
    show(out, ("rules", "stats"))


def show(out: dict, families: tuple[str, ...]) -> None:
    pct = lambda v: "   -" if v is None else f"{v:4.0%}"
    print(f"{'problem':31s} {'by':6s} caught recall precis false-alarm clear    rows/s")
    for kind in KINDS:
        for family in families:
            r = out[family][kind]
            print(f"{kind:31s} {family:6s} {pct(r['batch_detection'])}   {pct(r['row_recall'])}   {pct(r['row_precision'])}   "
                  f"{pct(r['false_alarm_batches'])}        {'  -' if r['clarity'] is None else format(r['clarity'], '3.1f')} {r['rows_per_second']:>10,}")


if __name__ == "__main__":
    main()
