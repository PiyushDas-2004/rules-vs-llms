"""The parser's decisions, tested without a model: labels in, input or questions out."""
import pytest

from project_a.advise import extra_deductions_needed, inr
from project_a.engine.rules_engine import compute
from project_a.llm.compile_rules import check_safe
from project_a.parser.amounts import amounts_in
from project_a.parser.parse import Amount, Extraction, Problem, decide
from project_a.schema import TaxInput


def labels(*amounts, **over) -> Extraction:
    base = dict(financial_year=None, age=30, rented_city=None, parent_ages=[], parents_called_senior=None,
                salary_is_ctc_or_package=False, claimed_without_amount=[], contradictions=[])
    return Extraction(amounts=[Amount(field=f, quote=q, rupees=r, period=p) for f, q, r, p in amounts], **{**base, **over})


SALARY = ("gross_salary", "12 lakh", 1_200_000, "year")


def test_complete_message_becomes_an_input_and_says_what_it_assumed():
    r = decide("I am 30, 12 lakh a year gross", labels(SALARY))
    assert r.input == TaxInput(age=30, gross_salary=1_200_000) and not r.questions
    assert "the year is FY 2024-25" in r.assumed and "80C investments" in r.assumed[1]


def test_monthly_pay_is_multiplied_by_code_not_by_the_model():
    r = decide("I am 30 and get 85,000 a month", labels(("gross_salary", "85,000", 85_000, "month")))
    assert r.input.gross_salary == 1_020_000


@pytest.mark.parametrize("quote, rupees", [("15 lakh", 1_500_000), ("12 lakh", 12_000_000)])
def test_an_amount_the_user_never_wrote_is_rejected(quote, rupees):
    r = decide("I am 30, 12 lakh a year gross", labels(("gross_salary", quote, rupees, "year")))
    assert r.input is None and "gross_salary" in r.questions and r.rejected


@pytest.mark.parametrize("text, x, field", [
    ("CTC 12 lakh, age 30", labels(SALARY, salary_is_ctc_or_package=True), "gross_salary"),
    ("12 lakh a year", labels(SALARY, age=None), "age"),
    ("12 lakh a year, a senior citizen", labels(SALARY, age=60), "age"),  # 60 is the model's guess, not in the text
    ("My salary is 60,000. Age 30.", labels(("gross_salary", "60,000", 60_000, "not_stated")), "gross_salary"),
    ("30, 12 lakh, some insurance", labels(SALARY, claimed_without_amount=["health_self"]), "health_self"),
    ("30, 12 lakh, no loan, loan interest", labels(SALARY, contradictions=[Problem(field="home_loan_interest", reason="")]), "home_loan_interest"),
    ("30, 12 lakh, rent 20,000 a month in Pune", labels(SALARY, ("rent_paid", "20,000", 20_000, "month"), rented_city="Pune"), "basic_da"),
    ("30, 12 lakh, parents' premium 40,000", labels(SALARY, ("health_parents", "40,000", 40_000, "year")), "parents_senior"),
])
def test_it_asks_instead_of_guessing(text, x, field):
    r = decide(text, x)
    assert r.input is None and field in r.questions


def test_it_does_not_ask_when_the_answer_cannot_change_the_tax():
    r = decide("30, 12 lakh, parents' premium 22,000", labels(SALARY, ("health_parents", "22,000", 22_000, "year")))
    assert r.input is not None  # below 25,000 the parents' age makes no difference


def test_basic_pay_without_a_period_is_a_question_only_if_it_could_be_monthly():
    text = "30, 12 lakh a year, basic {b}, HRA 3 lakh, rent 20,000 a month in Pune"
    def with_basic(quote, rupees):
        return decide(text.format(b=quote), labels(SALARY, ("basic_da", quote, rupees, "not_stated"), ("hra_received", "3 lakh", 300_000, "not_stated"),
                                                   ("rent_paid", "20,000", 20_000, "month"), rented_city="Pune"))
    assert list(with_basic("40,000", 40_000).questions) == ["basic_da"]
    clear = with_basic("5 lakh", 500_000)
    assert clear.input.basic_da == 500_000 and "3 lakh (HRA)" in clear.assumed[-1]


def test_two_investments_add_up_but_two_salaries_are_a_question():
    text = "30, 12 lakh, ppf 60k, elss 90k, 18 lakh"
    both = decide(text, labels(SALARY, ("sec80c", "60k", 60_000, "year"), ("sec80c", "90k", 90_000, "year")))
    assert both.input.sec80c == 150_000
    assert "gross_salary" in decide(text, labels(SALARY, ("gross_salary", "18 lakh", 1_800_000, "year"))).questions


@pytest.mark.parametrize("code", ["import os", "from subprocess import run", "open('x')", "eval('1')", "().__class__", "import decimal, sys"])
def test_generated_code_cannot_reach_outside(code):
    with pytest.raises(ValueError):
        check_safe(code)


def test_ordinary_generated_code_is_allowed():
    check_safe("from decimal import Decimal\nCAP = Decimal(150000)\ndef compute(t):\n    return {'old': min(t['sec80c'], CAP)}\n")


def test_break_even_is_exact():
    inp = TaxInput(age=32, gross_salary=1_200_000)
    r = compute(inp)
    need = extra_deductions_needed(inp, r)
    # Extra claims lower taxable income exactly as a lower salary would.
    old_tax = lambda cut: compute(TaxInput(age=32, gross_salary=1_200_000 - cut)).old.total_tax
    assert old_tax(need) < r.new.total_tax <= old_tax(need - 1)


@pytest.mark.parametrize("n, text", [(0, "Rs 0"), (999, "Rs 999"), (100_000, "Rs 1,00,000"), (12_345_678, "Rs 1,23,45,678"), (-50_000, "-Rs 50,000")])
def test_indian_commas(n, text):
    assert inr(n) == text


@pytest.mark.parametrize("text, number", [("12,00,000", 1_200_000), ("18.5 lakh", 1_850_000), ("50k", 50_000), ("2.4 crore", 24_000_000),
                                          ("pachaas hazaar", 50_000), ("9.5L", 950_000), ("22 LPA", 2_200_000)])
def test_indian_amounts(text, number):
    assert amounts_in(text) == [number]
