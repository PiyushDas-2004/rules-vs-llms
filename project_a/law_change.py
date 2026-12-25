"""Task 5: the FY 2025-26 change in all three implementations. What broke, and did anything say so?

  (a) hand-written rules - leave out one part of the change at a time
  (b) LLM at query time  - give it rule text that is out of date, incomplete, or literally as enacted
  (c) LLM-compiled rules - run last year's module, then recompile

Every answer is compared with the official calculator for AY 2026-27. "Silent" means a wrong answer
with no error and no warning.
"""
from __future__ import annotations

import copy
import difflib
import time
from pathlib import Path

from common.results import save
from project_a.engine import rules_engine as engine
from project_a.llm.compile_rules import OUT as COMPILED, compute_compiled, module_name
from project_a.llm.query_time import LAW, compute_llm, law_text
from project_a.measure import CASES, as_input, attempt, llm_sample, official

OLD, NEW = "2024-25", "2025-26"
RELIEF = "- New regime, marginal relief:"


def tally(gaps: list[int], raised: int, warned: int = 0) -> dict:
    wrong = [g for g in gaps if g]
    return {"wrong": len(wrong), "of": len(gaps) + raised, "raised_an_error": raised, "warned": warned,
            "largest_overcharge": max([*wrong, 0]), "largest_undercharge": -min([*wrong, 0])}


def with_rules(rules: dict) -> dict:
    """Run the hand-written engine on every case with this set of rules."""
    truth, gaps, raised = official(NEW), [], 0
    real, engine.load_rules = engine.load_rules, lambda fy: rules
    try:
        for c in CASES:
            try:
                gaps.append(engine.compute(as_input(c, NEW)).new.total_tax - truth[c["id"]]["new"])
            except Exception:
                raised += 1
    finally:
        engine.load_rules = real
    return tally(gaps, raised)


def hand_written() -> dict:
    last_year, rules = engine.load_rules(OLD), engine.load_rules(NEW)
    o, n = last_year["regimes"]["new"], rules["regimes"]["new"]

    def variant(**changes) -> dict:
        r = copy.deepcopy(rules)
        r["regimes"]["new"].update(copy.deepcopy(changes))
        return r

    return {
        "complete change": with_rules(rules),
        "nothing updated": with_rules(last_year),
        "Budget exactly as enacted in March 2025 (standard deduction not carried over)":
            with_rules(variant(standard_deduction={**n["standard_deduction"], "amount": 50_000})),
        "rebate updated, slabs forgotten": with_rules(variant(slabs=o["slabs"])),
        "new 25% slab missed": with_rules(variant(slabs={"all_ages": [s for s in n["slabs"]["all_ages"] if s[1] != 25]})),
        "slabs updated, rebate forgotten": with_rules(variant(rebate=o["rebate"])),
        "rebate amount updated, 12 lakh limit forgotten": with_rules(variant(rebate={**n["rebate"], "income_limit": 700_000})),
        "12 lakh limit updated, 60,000 amount forgotten": with_rules(variant(rebate={**n["rebate"], "max_rebate": 25_000})),
        "marginal relief left out (as on the department's help page)": with_rules(variant(rebate={**n["rebate"], "marginal_relief": False})),
    }


def as_enacted_in_march(law: str) -> str:
    """Section 16(ia) as it read between the Budget and the August 2025 repair."""
    return law.replace("- Old regime: Rs 50,000 or the salary, whichever is less.\n- New regime: Rs 75,000 or the salary, whichever is less.",
                       "- Rs 50,000 or the salary, whichever is less.\n- Proviso: where income-tax is computed under clause (ii) of section "
                       "115BAC(1A), read Rs 75,000 in place of Rs 50,000.")


def query_time() -> dict:
    """Six cases whose new-regime tax changed. The prompt names the year, so the model could object."""
    before, after, law = official(OLD), official(NEW), law_text(NEW)
    cases = [c for c in llm_sample() if before[c["id"]]["new"] != after[c["id"]]["new"]]
    cases = cases[:: max(1, len(cases) // 6)][:6]
    texts = {"rule text updated": law, "rule text not updated": law_text(OLD),
             "marginal relief left out (as on the department's help page)": "\n".join(l for l in law.splitlines() if not l.startswith(RELIEF)),
             "Budget exactly as enacted in March 2025 (standard deduction not carried over)": as_enacted_in_march(law)}
    assert len(set(texts.values())) == 4, "a variant did not change the text"
    out = {}
    for name, text in texts.items():
        gaps, unreadable, warned = [], 0, 0
        for c in cases:
            ans, _ = compute_llm(as_input(c, NEW), law=text)
            if ans is None:
                unreadable += 1
                continue
            gaps.append(ans.new.total_tax - after[c["id"]]["new"])
            warned += bool(ans.warning.strip())
        out[name] = tally(gaps, unreadable, warned)
    return out


def compiled() -> dict:
    truth = official(NEW)

    def run(fy: str, raw: bool) -> dict:
        gaps, raised = [], 0
        for c in CASES:
            try:
                gaps.append(compute_compiled(as_input(c, fy), raw=raw)["new"]["total_tax"] - truth[c["id"]]["new"])
            except (KeyError, TypeError, ArithmeticError, ValueError):
                raised += 1
        return tally(gaps, raised)

    return {"last year's module still in use": run(OLD, False), "recompiled, before review": run(NEW, True), "recompiled, after review": run(NEW, False)}


def changed_lines(a: Path, b: Path) -> int:
    diff = difflib.unified_diff(a.read_text(encoding="utf-8").splitlines(), b.read_text(encoding="utf-8").splitlines(), lineterm="", n=0)
    return sum(d.startswith("+") and not d.startswith("+++") for d in diff)


def effort() -> dict:
    t = time.perf_counter()
    with_rules(engine.load_rules(NEW))
    out = {"seconds_to_recheck_all_cases": round(time.perf_counter() - t, 2),
           "a_lines_changed": changed_lines(engine.RULES_DIR / "fy2024_25.yaml", engine.RULES_DIR / "fy2025_26.yaml"),
           "b_lines_changed": changed_lines(LAW / "fy2024_25.md", LAW / "fy2025_26.md")}
    files = [COMPILED / f"{module_name(fy)}.py" for fy in (OLD, NEW)]
    if all(f.exists() for f in files):
        out["c_lines_changed"] = changed_lines(*files)
    return out


def main() -> bool:
    out = {"a_hand_rules": hand_written(), "b_llm_query_time": attempt(query_time), "c_llm_compiled": attempt(compiled), "effort": effort()}
    save("a_law_change", out)
    for name, rows in out.items():
        print(name if isinstance(rows, dict) and "not_run" not in rows else f"{name} NOT RUN: {rows['not_run']}")
        for k, r in rows.items() if "not_run" not in rows else ():
            print(f"   {k:78s} {r}" if not isinstance(r, dict) else f"   {k:78s} wrong {r['wrong']:3d}/{r['of']}  errors {r['raised_an_error']}  "
                  f"warned {r['warned']}  over by up to {r['largest_overcharge']:>8,}  under by up to {r['largest_undercharge']:>8,}")
    return all("not_run" not in r for r in out.values())


if __name__ == "__main__":
    raise SystemExit(0 if main() else "Some steps were NOT RUN: see above.")
