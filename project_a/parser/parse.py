"""Free text -> TaxInput, or clarifying questions. The model labels; the rules decide.

The LLM only says which quoted number belongs to which field. Code then
  1. rejects any amount whose quote is not in the user's text or reads differently,
  2. does the arithmetic (month x 12, adding several 80C items),
  3. works out what is missing, ambiguous or contradictory, and asks instead of guessing,
  4. says out loud what it took for granted (the year, and claims the user never mentioned).
"""
from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, ValidationError

from common.llm import Reply, ask
from project_a.parser.amounts import amounts_in
from project_a.schema import TaxInput

Field = Literal["gross_salary", "basic_da", "hra_received", "rent_paid", "sec80c", "nps_80ccd1b",
                "health_self", "health_parents", "home_loan_interest"]


class Amount(BaseModel):
    field: Field
    quote: str
    rupees: int
    period: Literal["year", "month", "not_stated"]


class Problem(BaseModel):
    field: Literal["age", "metro", "parents_senior", "gross_salary", "basic_da", "hra_received", "rent_paid",
                   "sec80c", "nps_80ccd1b", "health_self", "health_parents", "home_loan_interest"]
    reason: str


class Extraction(BaseModel):
    financial_year: Optional[Literal["2024-25", "2025-26"]]
    age: Optional[int]
    rented_city: Optional[str]
    parent_ages: list[int]
    parents_called_senior: Optional[bool]
    salary_is_ctc_or_package: bool
    amounts: list[Amount]
    claimed_without_amount: list[Field]
    contradictions: list[Problem]


PROMPT = """Label the facts in a message from a salaried person in India. The message may be in English or
Hinglish. Do not calculate anything and do not fill gaps: if something is not stated, leave it out or null.

- amounts: one entry per amount. `quote` is copied exactly from the message, just the number and its unit
  (for example "18.5 lakh"). `rupees` is that number in rupees, before any monthly-to-yearly conversion.
  `period` is not_stated unless the message says it. If the person corrects themselves, keep only the correction.
- gross_salary: salary or pension before tax. sec80c: PPF, EPF, ELSS, LIC / life insurance, home-loan principal.
  nps_80ccd1b: own NPS contribution. health_self: health insurance for self, spouse or children.
  health_parents: health insurance for parents. home_loan_interest: interest on the home they live in.
- age: the person's own age in years, only if a number is given.
- rented_city: the city where they pay rent, only if named.
- claimed_without_amount: things they say they have but give no amount for.
- contradictions: statements that cannot all be true, with the field each one affects.

<message>
{text}
</message>"""

METROS = {"delhi", "new delhi", "mumbai", "bombay", "kolkata", "calcutta", "chennai", "madras"}
QUESTIONS = {
    "age": "How old are you? The old-regime slabs depend on whether you are under 60, 60 to 79, or 80 and over.",
    "gross_salary": "What is your gross salary for the full year, before tax? (Not CTC, which includes employer costs.)",
    "basic_da": "What is your yearly basic pay plus DA? The HRA exemption depends on it.",
    "hra_received": "How much HRA did you receive in the year?",
    "rent_paid": "How much rent did you pay in the year, for a home you do not own?",
    "metro": "Which city is the rented home in? Delhi, Mumbai, Kolkata and Chennai get a higher HRA limit.",
    "parents_senior": "Is either parent aged 60 or over? That raises the 80D limit from 25,000 to 50,000.",
    "sec80c": "How much did you put into 80C items (PPF, EPF, ELSS, life insurance, home-loan principal)?",
    "nps_80ccd1b": "How much did you put into NPS yourself?",
    "health_self": "How much did you pay for health insurance for yourself and your family?",
    "health_parents": "How much did you pay for your parents' health insurance?",
    "home_loan_interest": "How much home-loan interest did you pay this year on the house you live in?",
}


CLAIMS = {"hra_received": "HRA", "sec80c": "80C investments", "nps_80ccd1b": "own NPS contribution", "health_self": "health insurance",
          "health_parents": "parents' health insurance", "home_loan_interest": "home-loan interest"}
ADD_UP = ("sec80c", "health_self", "health_parents")  # several PPF or premium amounts are normal; two salaries are not


class ParseResult(BaseModel):
    input: Optional[TaxInput] = None
    questions: dict[str, str] = {}
    rejected: list[str] = []
    assumed: list[str] = []


def _squash(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def decide(text: str, x: Extraction) -> ParseResult:
    """All rules, no model: turn the labels into a complete input or a set of questions."""
    asks: dict[str, str] = {}
    rejected: list[str] = []
    values: dict[str, int] = {}
    seen: dict[str, set[int]] = {}
    undated: list[tuple[str, str]] = []
    for a in x.amounts:
        if _squash(a.quote) not in _squash(text) or a.rupees not in amounts_in(a.quote):
            rejected.append(f"{a.field}: {a.quote!r} read as {a.rupees}")
            asks[a.field] = QUESTIONS[a.field]
            continue
        if a.period == "not_stated":
            undated.append((a.field, a.quote))
        yearly = a.rupees * 12 if a.period == "month" else a.rupees
        seen.setdefault(a.field, set()).add(yearly)
        values[a.field] = values.get(a.field, 0) + yearly if a.field in ADD_UP else yearly
    for field, quote in undated:
        # Basic pay and HRA are unclear only if twelve times the figure would still fit into the salary.
        monthly_fits = field in ("basic_da", "hra_received") and 12 * values[field] <= values.get("gross_salary", 0)
        if field in ("gross_salary", "rent_paid") or monthly_fits:
            asks[field] = f"Is {quote} per month or per year?"
    for field, found in seen.items():
        if len(found) > 1 and field not in ADD_UP:
            asks[field] = f"I found two different figures ({', '.join(map(str, sorted(found)))}). " + QUESTIONS[field]
    for p in x.contradictions:
        asks[p.field] = QUESTIONS[p.field]
    for field in x.claimed_without_amount:
        asks.setdefault(field, QUESTIONS[field])

    if x.age is None or (x.age not in amounts_in(text)):
        asks.setdefault("age", QUESTIONS["age"])
    if x.salary_is_ctc_or_package or "gross_salary" not in values:
        asks.setdefault("gross_salary", QUESTIONS["gross_salary"])
    metro = False
    if values.get("rent_paid") or values.get("hra_received"):
        for field in ("basic_da", "hra_received", "rent_paid"):
            if field not in values:
                asks.setdefault(field, QUESTIONS[field])
        if not x.rented_city or _squash(x.rented_city) not in _squash(text):
            asks.setdefault("metro", QUESTIONS["metro"])
        else:
            metro = _squash(x.rented_city) in METROS
    by_age = any(a >= 60 for a in x.parent_ages) if x.parent_ages else None
    if x.parents_called_senior is not None and by_age is not None and x.parents_called_senior != by_age:
        asks["parents_senior"] = QUESTIONS["parents_senior"]
    senior = by_age if by_age is not None else x.parents_called_senior
    # Only ask when the answer can change the tax: below 25,000 both limits give the same result.
    if values.get("health_parents", 0) > 25_000 and senior is None:
        asks.setdefault("parents_senior", QUESTIONS["parents_senior"])

    if asks:
        return ParseResult(questions=asks, rejected=rejected)
    assumed = [] if x.financial_year else ["the year is FY 2024-25"]
    unclaimed = [name for field, name in CLAIMS.items() if field not in values]
    if unclaimed:
        assumed.append("nothing to claim for " + ", ".join(unclaimed))
    if yearly := [f"{quote} ({CLAIMS[field]})" for field, quote in undated if field in CLAIMS]:
        assumed.append("these are for the whole year: " + ", ".join(yearly))
    try:
        return ParseResult(input=TaxInput(fy=x.financial_year or "2024-25", age=x.age, metro=metro,
                                          parents_senior=bool(senior), **values), rejected=rejected, assumed=assumed)
    except ValidationError:
        # basic + HRA above gross: the figures cannot all be right.
        return ParseResult(questions={"gross_salary": QUESTIONS["gross_salary"]}, rejected=rejected)


def parse(text: str, repeat: int = 0) -> tuple[ParseResult, Extraction | None, Reply]:
    reply = ask("a_parser", PROMPT.format(text=text), Extraction, repeat)
    x = reply.parse(Extraction)
    if x is None:  # an unreadable answer is treated like an unreadable message: ask, never guess
        return ParseResult(questions={f: QUESTIONS[f] for f in ("age", "gross_salary")}), None, reply
    return decide(text, x), x, reply
