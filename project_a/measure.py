"""Task 4: accuracy, repeatability, latency, cost and traceability of the three implementations."""
from __future__ import annotations

import json
import random
import re
import statistics as st
import time
from pathlib import Path

from common.llm import STRONGER, LiveCallNeeded
from common.results import cpu_usd, save, wilson
from project_a.engine.rules_engine import compute
from project_a.llm.compile_rules import compute_compiled
from project_a.llm.query_time import compute_llm
from project_a.parser.parse import parse
from project_a.parser.regex_baseline import parse_regex
from project_a.schema import TaxInput

DATA = Path(__file__).parent / "data"
CASES = json.loads((DATA / "cases.json").read_text(encoding="utf-8"))
REGIMES = ("old", "new")
PARTS = ("taxable_income", "slab_tax", "rebate", "surcharge", "cess", "total_tax")
REPEATED = ("rebate_relief", "surcharge_edge", "realistic_mix")

# Which clause a step belongs to. Order matters: surcharge and cess lines also name a Finance Act.
CLAUSES = {"surcharge": r"surcharge", "cess": r"\bcess", "87A": r"87A", "10(13A)": r"10\(13A\)|\bHRA\b", "80CCD(1B)": r"80CCD",
           "80C": r"80C\b", "80D": r"80D", "24(b)": r"\b24\b", "16(ia)": r"\b16\b", "slabs": r"slab|schedule|115BAC"}


def official(fy: str) -> dict:
    return json.loads((DATA / f"official_{fy.replace('-', '_')}.json").read_text(encoding="utf-8"))


def by_category() -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = {}
    for c in CASES:
        groups.setdefault(c["category"], []).append(c)
    return groups


def llm_sample(size: int = 1) -> list[dict]:
    """A fixed share of every category and at least one of each, to stay inside the free tier."""
    out = []
    for g in by_category().values():
        n = max(1, round(len(g) * size / len(CASES)))
        out += [g[(2 * i + 1) * len(g) // (2 * n)] for i in range(n)]
    return out


def as_input(case: dict, fy: str) -> TaxInput:
    return TaxInput(**{**case["input"], "fy": fy})


def by_clause(lines) -> dict[str, list[float]]:
    """The amounts under each clause. Subtotals are not steps, so they are left out."""
    out: dict[str, list[float]] = {}
    for line in lines:
        label, amount, clause = (line["label"], line["amount"], line["clause"]) if isinstance(line, dict) else line
        if re.search(r"total|taxable|gross", str(label), re.I):
            continue
        key = next((k for k, pattern in CLAUSES.items() if re.search(pattern, f"{clause} {label}", re.I)), "none")
        out.setdefault(key, []).append(float(amount))
    return out


def traced(lines, reviewed_lines) -> bool:
    """Every rupee of the reviewed working appears under the same clause in this one. A charge and the
    relief from it may be one line or two, and signs may differ."""
    mine = by_clause(lines)

    def found(clause: str, want: float) -> bool:
        amounts = mine.get(clause, [0.0])
        sizes = sorted(map(abs, amounts))
        return any(abs(got - want) <= 1 for got in (abs(sum(amounts)), sum(sizes), sizes[-1] - sum(sizes[:-1])))

    return all(found(k, abs(sum(v))) for k, v in by_clause(reviewed_lines).items())


def hand(inp: TaxInput) -> dict:
    return compute(inp).model_dump()


def run_local(fn, fy: str) -> dict:
    """Implementations (a) and (c): no model at run time, so every case is checked."""
    truth, seconds = official(fy), []
    right = trace = crashed = 0
    for c in CASES:
        inp = as_input(c, fy)
        try:
            t = time.perf_counter()
            r = fn(inp)
            seconds.append(time.perf_counter() - t)
            right += all(r[g]["total_tax"] == truth[c["id"]][g] for g in REGIMES)
            trace += all(traced(r[g]["lines"], hand(inp)[g]["lines"]) for g in REGIMES)
        except (KeyError, TypeError, ArithmeticError, ValueError):
            crashed += 1
    same = all(len({json.dumps(fn(as_input(c, fy)), default=str) for _ in range(10)}) == 1 for c in CASES[::40])
    return {"cases": len(CASES), "exact": right, "exact_95": wilson(right, len(CASES)), "crashed": crashed, "identical_over_10_runs": same,
            "median_ms": round(st.median(seconds) * 1000, 3), "usd_per_1000": cpu_usd(sum(seconds) / len(seconds) * 1000),
            "traceable": trace}


def run_llm(fy: str, model: str | None = None) -> dict:
    truth, sample = official(fy), llm_sample()
    right = one_regime = trace = unreadable = 0
    replies, gaps, wrong = [], [], []
    for c in sample:
        inp = as_input(c, fy)
        try:
            ans, reply = compute_llm(inp, model=model)
        except LiveCallNeeded:
            if model != STRONGER:
                raise
            continue  # its free daily limit is about 20 calls, so it covers only part of the sample
        replies.append(reply)
        if ans is None:
            unreadable += 1
            continue
        got, reviewed = {g: getattr(ans, g) for g in REGIMES}, hand(inp)
        ok = [got[g].total_tax == truth[c["id"]][g] for g in REGIMES]
        gaps += [abs(got[g].total_tax - truth[c["id"]][g]) for g in REGIMES]
        first_wrong = lambda g: next((p for p in PARTS if abs(getattr(got[g], p) - reviewed[g][p]) > 1), "total_tax")
        wrong += [{"case": c["id"], "category": c["category"], "regime": g, "got": got[g].total_tax, "official": truth[c["id"]][g],
                   "first_wrong_step": first_wrong(g)}
                  for g, good in zip(REGIMES, ok) if not good]
        right += all(ok)
        one_regime += sum(ok)
        trace += all(traced([line.model_dump() for line in got[g].lines], reviewed[g]["lines"]) for g in REGIMES)
    if not replies:
        raise LiveCallNeeded("no saved answer from the stronger model")
    seconds = sorted(r.seconds for r in replies)
    return {"cases": len(replies), "exact": right, "exact_95": wilson(right, len(replies)), "exact_by_regime": one_regime,
            "unreadable": unreadable, "largest_error": max(gaps), "median_error_when_wrong": st.median([g for g in gaps if g] or [0]),
            "median_ms": round(st.median(seconds) * 1000), "slowest_ms": round(seconds[-1] * 1000),
            "usd_per_1000": sum(r.usd for r in replies) / len(replies) * 1000,
            "tokens_in": round(st.mean(r.input_tokens for r in replies)), "tokens_out": round(st.mean(r.output_tokens for r in replies)),
            "traceable": trace, "model": replies[0].model, "wrong": wrong}


def repeats(fy: str = "2024-25") -> list[dict]:
    """The same input ten times."""
    truth, groups, out = official(fy), by_category(), []
    for name in REPEATED:
        c, totals = groups[name][len(groups[name]) // 2], []
        for k in range(10):
            ans, _ = compute_llm(as_input(c, fy), repeat=k)
            totals.append((ans.old.total_tax, ans.new.total_tax) if ans else None)
        want = (truth[c["id"]]["old"], truth[c["id"]]["new"])
        out.append({"case": c["id"], "category": name, "different_answers": len(set(totals)), "right_out_of_10": totals.count(want)})
    return out


def random_input(rng: random.Random, fy: str) -> TaxInput:
    edges = (300_000, 500_000, 700_000, 1_000_000, 1_200_000, 5_000_000, 10_000_000, 20_000_000, 50_000_000)
    gross = rng.choice((rng.randrange(3_000_000), rng.randrange(80_000_000), rng.choice(edges) + rng.randrange(-150_000, 400_000)))
    basic = int(gross * rng.uniform(0.2, 0.5))
    claim = lambda top: rng.choice((0, rng.randrange(top)))
    return TaxInput(fy=fy, age=rng.randrange(18, 95), gross_salary=gross, basic_da=basic, hra_received=int(basic * rng.uniform(0, 0.6)),
                    rent_paid=claim(1_200_000), metro=rng.random() < 0.5, sec80c=claim(250_000), nps_80ccd1b=claim(90_000),
                    health_self=claim(80_000), health_parents=claim(80_000), parents_senior=rng.random() < 0.5,
                    home_loan_interest=claim(400_000))


def disagreements(fy: str, raw: bool = False, n: int = 20_000) -> dict:
    """Release check: the hand-written and the LLM-compiled rules must agree on random people too."""
    rng, count, largest, first = random.Random(2024), 0, 0, None
    for _ in range(n):
        inp = random_input(rng, fy)
        a, c = hand(inp), compute_compiled(inp, raw)
        gap = max(abs(a[g][p] - c[g][p]) for g in REGIMES for p in PARTS)
        if gap:
            count, largest = count + 1, max(largest, gap)
            first = first or inp.model_dump()
    return {"random_inputs": n, "disagreements": count, "largest_gap": largest, "first": first}


def parser(fn, name: str) -> dict:
    people = json.loads((DATA / "descriptions.json").read_text(encoding="utf-8"))
    right, total = {"complete": 0, "ask": 0}, {"complete": 0, "ask": 0}
    styles: dict[str, list[int]] = {}
    wrong_and_silent, missed, replies = 0, [], []
    for d in people:
        r = fn(d["text"])
        if isinstance(r, tuple):
            r, _, reply = r
            replies.append(reply)
        if d["expect"] == "complete":
            good = r.input == TaxInput(**d["input"])
        else:
            good = r.input is None and all(any(f in r.questions for f in g) for g in d["ask_about"])
        total[d["expect"]] += 1
        right[d["expect"]] += good
        tally = styles.setdefault(d["style"], [0, 0])
        tally[0] += good
        tally[1] += 1
        wrong_and_silent += r.input is not None and not good
        if not good:
            missed.append({"id": d["id"], "style": d["style"], "got": r.model_dump(exclude_none=True, exclude_defaults=True)})
    out = {"parser": name, "complete_right": right["complete"], "complete_of": total["complete"], "ask_right": right["ask"], "ask_of": total["ask"],
           "right_95": wilson(sum(right.values()), len(people)), "wrong_with_no_question": wrong_and_silent, "by_style": styles, "missed": missed}
    if replies:
        out |= {"usd_per_1000": sum(r.usd for r in replies) / len(replies) * 1000,
                "median_ms": round(st.median(r.seconds for r in replies) * 1000), "model": replies[0].model}
    return out


def attempt(fn, *args) -> dict | list:
    """A step that needs an answer we do not have is marked NOT RUN. It is never filled in."""
    try:
        return fn(*args)
    except (LiveCallNeeded, ModuleNotFoundError) as err:
        return {"not_run": str(err)}


def main() -> bool:
    out: dict = {}
    for fy in ("2024-25", "2025-26"):
        out[fy] = {"a_hand_rules": run_local(hand, fy), "b_llm_query_time": attempt(run_llm, fy),
                   "c_compiled_raw": attempt(run_local, lambda inp: compute_compiled(inp, raw=True), fy),
                   "c_compiled_reviewed": attempt(run_local, compute_compiled, fy), "a_versus_c_raw": attempt(disagreements, fy, True),
                   "a_versus_c": attempt(disagreements, fy)}
        for k, v in out[fy].items():
            print(fy, k, {a: b for a, b in v.items() if a != "wrong"}, flush=True)
    out["stronger_model"] = attempt(run_llm, "2024-25", STRONGER)
    print("stronger model", {k: v for k, v in out["stronger_model"].items() if k != "wrong"}, flush=True)
    out["repeats"] = attempt(repeats)
    out["parsers"] = [parser(parse_regex, "rules only"), attempt(parser, parse, "LLM labels, rules decide")]
    for p in out["parsers"]:
        print({k: v for k, v in p.items() if k != "missed"})
    print(out["repeats"])
    save("a_measure", out)
    return "not_run" not in json.dumps(out)


if __name__ == "__main__":
    raise SystemExit(0 if main() else "Some steps were NOT RUN: see above.")
