"""End to end: what the pipeline catches, what it costs, and what the LLM adds.

The same batches go through the pipeline with and without the LLM, so the difference between the
two columns is what the LLM is worth.
"""
from __future__ import annotations

import sys
import time
from collections import Counter

import numpy as np

from common.llm import LiveCallNeeded
from common.results import cpu_usd, load, save, wilson
from project_b.batches import rng_for, split, spread
from project_b.evaluate import CAUGHT, named
from project_b.injector import BATCH_LEVEL, KINDS, inject
from project_b.pipeline.hybrid import Hybrid
from project_b.unseen import STYLES, examples

TEXT_KINDS = {"complaint_descriptor_mismatch", "resolution_contradicts_status", "personal_data"}  # these cost LLM calls
RATES = (0.02, 0.005)


def damaged(clean):
    """(group, name, batch, truth): the 12 types at two rates, then every unseen style."""
    for kind in KINDS:
        for rate in RATES[:1] if kind in BATCH_LEVEL else RATES:
            for i, b in enumerate(spread(clean, 5 if kind in TEXT_KINDS else 20)):
                yield f"seen at {rate:.1%}", kind, *inject(b, kind, rate, rng_for(kind, i))
    for kind, styles in STYLES.items():
        for style in styles:
            for b, truth in examples(style, kind, clean, 2 if kind in TEXT_KINDS else 5):
                yield "unseen", style.__name__, b, truth


def outcome(alerts, truth) -> tuple[bool, float | None]:
    """Did any alert point at the damage, and what share of the damaged rows did the alerts cover?"""
    if truth.rows is None:
        return any(named(truth, a.message) for a in alerts), None
    cover = [np.isin(truth.rows, a.rows) for a in alerts if a.rows is not None]
    return any(c.mean() >= CAUGHT for c in cover), float(np.any(cover, axis=0).mean()) if cover else 0.0


def summary(results: list[tuple[bool, float | None]]) -> dict:
    hits, recall = sum(r[0] for r in results), [r[1] for r in results if r[1] is not None]
    return {"batches": len(results), "caught": hits / len(results), "caught_95": wilson(hits, len(results)),
            "row_recall": float(np.mean(recall)) if recall else None}


def main() -> bool:
    ref, clean, raw = split()
    pipe = Hybrid(ref)
    quiet = {"clean": list(spread(clean, 80)), "raw": list(spread(raw, 85))}
    broken = list(damaged(clean))

    growth = []  # values waiting for the LLM as real rows arrive
    for i, b in enumerate(quiet["raw"], 1):
        pipe.enqueue(b)
        growth.append((i * len(b), sum(map(len, pipe.queue.values()))))
    for b in quiet["clean"] + [b for _, _, b, _ in broken]:
        pipe.enqueue(b)
    out: dict = {"levels": pipe.levels, "llm_values_as_rows_arrive": growth[::12], "alert_examples": {}}

    ways = {"without_llm": pipe.without_llm}
    try:
        queued = sum(map(len, pipe.queue.values()))
        pipe.review()
        ways["with_llm"] = pipe.judged
        usd, left = sum(r.usd for r in pipe.llm.replies), sum(map(len, pipe.queue.values()))
        city = {k: sum(int(r["n"]) for r in load("b_profile_full")[k]["rows"]) for k in ("distinct_texts_by_status", "distinct_descriptors_by_type")}
        out["llm"] = {"model": pipe.llm.replies[0].model, "calls": len(pipe.llm.replies), "values": queued, "left_unjudged": left, "usd": usd,
                      "usd_per_1000_values": usd / queued * 1000,
                      "usual_texts": len(pipe.usual_texts), "usual_texts_called_contradictions":
                          sum(bool(pipe.verdicts.get(v, {}).get("resolution_contradicts_status")) for v in pipe.usual_texts), "seconds_per_call": float(np.median([r.seconds for r in pipe.llm.replies])),
                      "values_in_a_year_of_city_data": city, "usd_for_a_year_of_city_data": usd / queued * sum(city.values())}
    except LiveCallNeeded as err:
        out["llm"] = {"not_run": str(err)}

    def run(b) -> dict:
        local = pipe.local(b)
        return {name: local + way(b) for name, way in ways.items()}

    for name, batches in quiet.items():
        runs = [run(b) for b in batches]
        out[name] = {"batches": len(batches)} | {w: {"with_any_alert": sum(bool(r[w]) for r in runs),
                                                      "by_kind": dict(Counter(k for r in runs for k in {a.kind for a in r[w]}))} for w in ways}
    tally: dict = {}
    for group, name, b, truth in broken:
        for way, alerts in run(b).items():
            tally.setdefault(group, {}).setdefault(name, {}).setdefault(way, []).append(outcome(alerts, truth))
            for a in alerts:
                out["alert_examples"].setdefault(a.kind, {}).setdefault(a.stage, a.message[:300])
    out["caught"] = {g: {n: {w: summary(r) for w, r in ways_.items()} for n, ways_ in names.items()} for g, names in tally.items()}

    big = raw.head(100_000)
    start = time.perf_counter()
    pipe.run(big)
    speed = len(big) / (time.perf_counter() - start)
    out["rows_per_second"], out["cpu_usd_per_million_rows"] = round(speed), cpu_usd(1e6 / speed)
    save("b_pipeline", out)

    for name in quiet:
        print(name, "batches with an alert:", {w: f"{out[name][w]['with_any_alert']} of {out[name]['batches']} {out[name][w]['by_kind']}" for w in ways})
    for group, names in out["caught"].items():
        print(f"\n{group}")
        for name, v in names.items():
            print(f"  {name:44s}" + "   ".join(f"{w} {x['caught']:4.0%}" + (f" (rows {x['row_recall']:4.0%})" if x["row_recall"] is not None else "") for w, x in v.items()))
    print("\nrows per second on one core:", out["rows_per_second"], "| values for the LLM as rows arrive:", out["llm_values_as_rows_arrive"])
    print("LLM:", out["llm"])
    return "with_llm" in ways


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
