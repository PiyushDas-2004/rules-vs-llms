"""The product, end to end: plain language in, the cheaper regime and the reason out.

  python -m project_a.advise "I am 32 and my gross salary is Rs 12,00,000 a year. No investments and no rent."
  python -m project_a.advise --form '{"age": 32, "gross_salary": 1200000, "sec80c": 150000}'

The LLM only labels the message. If it is unavailable, the form still works, because the tax itself
never needs a model.
"""
from __future__ import annotations

import json
import sys
from decimal import Decimal

from common.llm import LiveCallNeeded
from project_a.engine.rules_engine import _tax_on, compute, load_rules
from project_a.parser.parse import parse
from project_a.schema import TaxInput, TaxResult


def inr(n: float) -> str:
    """12345678 -> 1,23,45,678"""
    s, sign = str(abs(int(n))), "-" if n < 0 else ""
    head, tail = s[:-3], s[-3:]
    while len(head) > 2:
        head, tail = head[:-2], f"{head[-2:]},{tail}"
    return f"{sign}Rs {head + ',' if head else ''}{tail}"


def extra_deductions_needed(inp: TaxInput, r: TaxResult) -> int | None:
    """How much more would you have to claim before the old regime wins? Found by halving the range."""
    rules, low, high = load_rules(inp.fy), 0, r.old.taxable_income
    old_tax = lambda cut: _tax_on(Decimal(r.old.taxable_income - cut), inp.age, rules["regimes"]["old"], rules)[0]
    if old_tax(high) >= r.new.total_tax:
        return None  # not even a zero income in the old regime beats a nil tax
    while high - low > 1:
        mid = (low + high) // 2
        low, high = (low, mid) if old_tax(mid) < r.new.total_tax else (mid, high)
    return high


def report(inp: TaxInput) -> str:
    r = compute(inp)
    out = []
    for g in (r.old, r.new):
        out += [f"{g.regime.upper()} REGIME", *(f"  {l.label:33s}{inr(l.amount):>17s}   {l.clause}" for l in g.lines),
                f"  {'Tax for the year':33s}{inr(g.total_tax):>17s}", ""]
    if r.saving == 0:
        return "\n".join([*out, f"Both regimes cost the same. The new regime applies unless you opt out (FY {r.fy})."])
    out.append(f"Choose the {r.recommended.upper()} regime for FY {r.fy}: it saves {inr(r.saving)}.")
    cut = r.new.taxable_income - r.old.taxable_income
    if r.recommended == "old":
        out.append(f"Your claims make taxable income {inr(cut)} lower there, which outweighs the new regime's lower rates.")
    else:
        need = extra_deductions_needed(inp, r)
        out.append(f"Your claims make taxable income {inr(cut)} lower in the old regime, but its rates are higher." if cut > 0 else
                   "Your claims do not make up for the new regime's larger standard deduction and lower rates.")
        out.append(f"You would need about {inr(need)} more in deductions for the old regime to win." if need else
                   "No amount of deductions would make the old regime cheaper.")
    return "\n".join(out)


def main(args: list[str]) -> str:
    if args[0] == "--form":
        return report(TaxInput(**json.loads(args[1])))
    try:
        result, _, _ = parse(" ".join(args))
    except LiveCallNeeded:
        return "The language model is not available. Use --form with your figures: the tax does not need it."
    if result.questions:
        return "I need to know more before I can answer:\n" + "\n".join(f"  - {q}" for q in result.questions.values())
    return "\n".join([report(result.input), *(f"I assumed {a}." for a in result.assumed)])


if __name__ == "__main__":
    print(main(sys.argv[1:]) if len(sys.argv) > 1 else __doc__)
