"""Rule-only baseline: keyword patterns, no model. It shows what the LLM has to beat."""
from __future__ import annotations

import re

from pydantic import ValidationError

from project_a.parser.amounts import AMOUNT, amounts_in
from project_a.parser.parse import METROS, QUESTIONS, ParseResult
from project_a.schema import TaxInput

KEYWORDS = {
    "gross_salary": r"gross|salary|pension|\bsal\b|\bearn|i make",
    "basic_da": r"\bbasic\b",
    "hra_received": r"\bhra\b",
    "rent_paid": r"\brent\b(?! regime)|kiraya",
    "sec80c": r"\b80c\b|\bppf\b|\bepf\b|\belss\b|\blic\b|life insurance|principal",
    "nps_80ccd1b": r"\bnps\b",
    "health_parents": r"parents'? health|(?:papa|mummy|father|mother|parents).{0,40}(?:mediclaim|health)",
    "health_self": r"health insurance|mediclaim",
    "home_loan_interest": r"loan interest|loan int\b|byaaj|home loan ka interest",
}
AGE = [r"\b(\d{2})[- ]?(?:years?|yrs?|saal)\b(?! ke)", r"\bage:? ?(\d{2})\b", r"\bumar (\d{2})\b", r"\bi'?a?m (\d{2})\b",
       r"\bmain (\d{2}) ka\b", r"\bturned (\d{2})\b"]
MONTHLY = r"per month|a month|/month|mahin"
YEARLY = r"a year|per year|per annum|p\.a\.|yearly|annual|/yr|saal|for the year"


def parse_regex(text: str) -> ParseResult:
    low = text.lower()
    asks: dict[str, str] = {}
    values: dict[str, int] = {}
    ages = [int(m) for p in AGE for m in re.findall(p, low)]
    if not ages:
        asks["age"] = QUESTIONS["age"]
    for clause in re.split(r"[.|/;](?!\d)|,(?!\d)| and | aur ", low):
        money = [m for m in AMOUNT.finditer(clause) if amounts_in(m.group())[0] >= 1_000]
        field = next((f for f, p in KEYWORDS.items() if re.search(p, clause)), None)
        if not money or not field:
            continue
        rupees = amounts_in(money[0].group())[0]
        if re.search(MONTHLY, clause):
            rupees *= 12
        elif field == "gross_salary" and not re.search(YEARLY, low):
            asks[field] = f"Is {money[0].group()} per month or per year?"
        values[field] = values.get(field, 0) + rupees if field == "sec80c" else rupees
    if "gross_salary" not in values or re.search(r"\bctc\b|package", low):
        asks["gross_salary"] = QUESTIONS["gross_salary"]
    city = re.search(r"\bin (\w+)|(\w+) mein", low)
    if values.get("rent_paid") or values.get("hra_received"):
        for field in ("basic_da", "hra_received", "rent_paid"):
            if field not in values:
                asks[field] = QUESTIONS[field]
        if not city:
            asks["metro"] = QUESTIONS["metro"]
    metro = bool(city) and (city.group(1) or city.group(2)) in METROS
    if asks:
        return ParseResult(questions=asks)
    try:
        return ParseResult(input=TaxInput(fy="2025-26" if "2025-26" in low else "2024-25", age=ages[-1], metro=metro,
                                          parents_senior=bool(re.search(r"above 6\d|7\d saal", low)), **values))
    except ValidationError:
        return ParseResult(questions={"gross_salary": QUESTIONS["gross_salary"]})
