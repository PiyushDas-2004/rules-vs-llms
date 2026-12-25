"""Measure LLM review with the same scorer as the other families, on known and unseen fault styles.

It gets fewer and shorter batches, to stay inside the free tier, so its intervals are wider. The
prompts name the 12 problems, as the rules do, but were written before the unseen styles. Added
since: example values in the batch summary, and a reason with each verdict.
"""
from __future__ import annotations

import sys

import numpy as np

from common.llm import LiveCallNeeded
from common.results import load, save
from project_b.batches import split
from project_b.detectors.llm_review import GROUP, LLM
from project_b.evaluate import Plan, score
from project_b.injector import BATCH_LEVEL, KINDS
from project_b.unseen import STYLES, caught_share, examples, rows_from_an_earlier_batch

ROWS, WHOLE, VALUES = Plan(bad=4, clean=8, rate=0.10, size=40), Plan(bad=4, clean=6), Plan(bad=3, clean=3)
IN_A_YEAR = {"complaint_descriptor_mismatch": "distinct_descriptors_by_type", "resolution_contradicts_status": "distinct_texts_by_status",
             "personal_data": "distinct_texts_by_status"}  # judged once per distinct value


def plan_for(kind: str) -> Plan:
    return WHOLE if kind in BATCH_LEVEL else VALUES if kind in IN_A_YEAR else ROWS


def cost(kind: str, replies: list) -> dict:
    """Price and speed. A value is paid for once, so those checks are priced on a real year of city data."""
    usd, seconds = np.mean([r.usd for r in replies]), float(np.median([r.seconds for r in replies]))
    if kind in IN_A_YEAR:
        profile = load("b_profile_full")
        values, rows = sum(int(r["n"]) for r in profile[IN_A_YEAR[kind]]["rows"]), int(profile["total_rows"]["rows"][0]["n"])
        rows_per_call = rows / (values / GROUP)
    else:
        rows_per_call = plan_for(kind).size
    return {"model": replies[0].model, "calls": len(replies), "seconds_per_call": seconds, "rows_per_call": round(rows_per_call),
            "usd_per_million_rows": float(usd / rows_per_call * 1e6), "rows_per_second": round(rows_per_call / seconds)}


def main() -> bool:
    ref, clean, _ = split()
    llm, out = LLM(ref), {"seen": {}, "unseen": {}}
    try:
        for kind in KINDS:
            first = len(llm.replies)
            row = score(llm, kind, clean, plan_for(kind))
            out["seen"][kind] = row | cost(kind, llm.replies[first:])
            print(f"{kind:31s} caught {row['batch_detection']:4.0%}  false alarms {row['false_alarm_batches']:4.0%}  {row['example_alert'][:110]}", flush=True)
        for kind, styles in STYLES.items():
            for style in styles:
                if style is rows_from_an_earlier_batch:
                    continue  # nothing inside one batch gives this away
                share = caught_share(llm, kind, examples(style, kind, clean, 1, plan_for(kind).size))
                out["unseen"][style.__name__] = {"kind": kind, "llm": share}
                print(f"{kind:31s} {style.__name__:44s} caught {share:4.0%}", flush=True)
        out["unseen"][rows_from_an_earlier_batch.__name__] = {"kind": "exact_duplicate", "llm": 0.0}
        out["mean_unseen"] = float(np.mean([np.mean([out["unseen"][s.__name__]["llm"] for s in styles]) for styles in STYLES.values()]))
    except LiveCallNeeded as err:
        out["not_run"] = str(err)
        print("NOT RUN:", err)
    out["unreadable_answers"] = llm.unreadable
    save("b_llm", out)
    return "not_run" not in out


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
