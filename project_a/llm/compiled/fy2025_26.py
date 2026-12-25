"""Written by gemini-helium from llm/law/fy2025_26.md, then corrected: see REVIEW.md."""
from decimal import Decimal

__all__ = ["compute"]

_ZERO = Decimal("0")

# Section 16(ia): standard deduction
_STD_DED_OLD = Decimal("50000")  # Section 16(ia)
_STD_DED_NEW = Decimal("75000")  # Section 16(ia)

# Section 10(13A) with Rule 2A: HRA exemption (old regime only)
_HRA_RENT_SALARY_RATE = Decimal("0.10")  # Section 10(13A) with Rule 2A
_HRA_METRO_RATE = Decimal("0.50")  # Section 10(13A) with Rule 2A
_HRA_NON_METRO_RATE = Decimal("0.40")  # Section 10(13A) with Rule 2A

# Section 24(b) with section 71(3A): home-loan interest, self-occupied house
_HOME_LOAN_INTEREST_CAP = Decimal("200000")  # Section 24(b) with section 71(3A)

# Chapter VI-A deductions (old regime only)
_SEC_80C_CAP = Decimal("150000")  # Section 80C (with 80CCE)
_SEC_80CCD1B_CAP = Decimal("50000")  # Section 80CCD(1B)
_SEC_80D_SELF_CAP = Decimal("25000")  # Section 80D
_SEC_80D_SELF_SENIOR_CAP = Decimal("50000")  # Section 80D
_SEC_80D_PARENTS_CAP = Decimal("25000")  # Section 80D
_SEC_80D_PARENTS_SENIOR_CAP = Decimal("50000")  # Section 80D

# Age thresholds
_SENIOR_AGE = 60  # Section 80D; Finance Act 2026, First Schedule, Part I-A, Paragraph A
_SUPER_SENIOR_AGE = 80  # Finance Act 2026, First Schedule, Part I-A, Paragraph A

# Finance Act 2026, First Schedule, Part I-A, Paragraph A: slab rates, old regime
_OLD_SLABS_BELOW_60 = (
    (Decimal("250000"), Decimal("0")),  # Finance Act 2026, First Schedule, Part I-A, Paragraph A
    (Decimal("500000"), Decimal("0.05")),  # Finance Act 2026, First Schedule, Part I-A, Paragraph A
    (Decimal("1000000"), Decimal("0.20")),  # Finance Act 2026, First Schedule, Part I-A, Paragraph A
    (None, Decimal("0.30")),  # Finance Act 2026, First Schedule, Part I-A, Paragraph A
)
_OLD_SLABS_60_TO_79 = (
    (Decimal("300000"), Decimal("0")),  # Finance Act 2026, First Schedule, Part I-A, Paragraph A
    (Decimal("500000"), Decimal("0.05")),  # Finance Act 2026, First Schedule, Part I-A, Paragraph A
    (Decimal("1000000"), Decimal("0.20")),  # Finance Act 2026, First Schedule, Part I-A, Paragraph A
    (None, Decimal("0.30")),  # Finance Act 2026, First Schedule, Part I-A, Paragraph A
)
_OLD_SLABS_80_PLUS = (
    (Decimal("500000"), Decimal("0")),  # Finance Act 2026, First Schedule, Part I-A, Paragraph A
    (Decimal("1000000"), Decimal("0.20")),  # Finance Act 2026, First Schedule, Part I-A, Paragraph A
    (None, Decimal("0.30")),  # Finance Act 2026, First Schedule, Part I-A, Paragraph A
)

# Section 115BAC(1A)(iii): slab rates, new regime (all ages)
_NEW_SLABS = (
    (Decimal("400000"), Decimal("0")),  # Section 115BAC(1A)(iii)
    (Decimal("800000"), Decimal("0.05")),  # Section 115BAC(1A)(iii)
    (Decimal("1200000"), Decimal("0.10")),  # Section 115BAC(1A)(iii)
    (Decimal("1600000"), Decimal("0.15")),  # Section 115BAC(1A)(iii)
    (Decimal("2000000"), Decimal("0.20")),  # Section 115BAC(1A)(iii)
    (Decimal("2400000"), Decimal("0.25")),  # Section 115BAC(1A)(iii)
    (None, Decimal("0.30")),  # Section 115BAC(1A)(iii)
)

# Section 87A: rebate
_OLD_REBATE_LIMIT = Decimal("500000")  # Section 87A
_OLD_REBATE_CAP = Decimal("12500")  # Section 87A
_NEW_REBATE_LIMIT = Decimal("1200000")  # Section 87A
_NEW_REBATE_CAP = Decimal("60000")  # Section 87A

# Surcharge bands (upper income bound or None, rate)
_OLD_SURCHARGE_BANDS = (
    (Decimal("5000000"), Decimal("0")),  # Finance Act 2026, First Schedule, Part I-A
    (Decimal("10000000"), Decimal("0.10")),  # Finance Act 2026, First Schedule, Part I-A
    (Decimal("20000000"), Decimal("0.15")),  # Finance Act 2026, First Schedule, Part I-A
    (Decimal("50000000"), Decimal("0.25")),  # Finance Act 2026, First Schedule, Part I-A
    (None, Decimal("0.37")),  # Finance Act 2026, First Schedule, Part I-A
)
_NEW_SURCHARGE_BANDS = (
    (Decimal("5000000"), Decimal("0")),  # Finance Act 2026, section 2(4)-(5)
    (Decimal("10000000"), Decimal("0.10")),  # Finance Act 2026, section 2(4)-(5)
    (Decimal("20000000"), Decimal("0.15")),  # Finance Act 2026, section 2(4)-(5)
    (Decimal("50000000"), Decimal("0.25")),  # Finance Act 2026, section 2(4)-(5)
    (None, Decimal("0.25")),  # Finance Act 2026, section 2(4)-(5)
)

# Finance Act 2026, section 2(6): health and education cess
_CESS_RATE = Decimal("0.04")  # Finance Act 2026, section 2(6)

# Clause labels
_CLAUSE_STD_DED = "Section 16(ia)"
_CLAUSE_HRA = "Section 10(13A) with Rule 2A"
_CLAUSE_HOME_LOAN = "Section 24(b) with section 71(3A)"
_CLAUSE_80C = "Section 80C (with 80CCE)"
_CLAUSE_80CCD1B = "Section 80CCD(1B)"
_CLAUSE_80D = "Section 80D"
_CLAUSE_OLD_SLABS = "Finance Act 2026, First Schedule, Part I-A, Paragraph A"
_CLAUSE_NEW_SLABS = "Section 115BAC(1A)(iii)"
_CLAUSE_87A = "Section 87A"
_CLAUSE_OLD_SURCHARGE = "Finance Act 2026, First Schedule, Part I-A"
_CLAUSE_NEW_SURCHARGE = "Finance Act 2026, section 2(4)-(5)"
_CLAUSE_CESS = "Finance Act 2026, section 2(6)"


def _drop_paise(amount: Decimal) -> int:
    return int(amount)


def _apply_deduction(
    remaining: Decimal,
    amount: Decimal,
    label: str,
    clause: str,
    lines: list,
) -> Decimal:
    deduction = min(max(_ZERO, amount), remaining)
    if deduction > _ZERO:
        lines.append((label, -_drop_paise(deduction), clause))
    return remaining - deduction


def _compute_hra_exemption(t: dict) -> Decimal:
    rent_paid = max(_ZERO, Decimal(t["rent_paid"]))
    if rent_paid <= _ZERO:
        return _ZERO
    basic_da = max(_ZERO, Decimal(t["basic_da"]))
    hra_received = max(_ZERO, Decimal(t["hra_received"]))
    excess_rent = max(_ZERO, rent_paid - _HRA_RENT_SALARY_RATE * basic_da)
    city_rate = _HRA_METRO_RATE if t["metro"] else _HRA_NON_METRO_RATE
    city_cap = city_rate * basic_da
    # Corrected: paise dropped, as the department's HRA calculator does. The rule text had not said so.
    return Decimal(_drop_paise(min(hra_received, excess_rent, city_cap)))


def _old_slabs_for_age(age: int) -> tuple:
    if age >= _SUPER_SENIOR_AGE:
        return _OLD_SLABS_80_PLUS
    if age >= _SENIOR_AGE:
        return _OLD_SLABS_60_TO_79
    return _OLD_SLABS_BELOW_60


def _compute_slab_tax(income: Decimal, slabs: tuple) -> Decimal:
    tax = _ZERO
    lower = _ZERO
    for upper, rate in slabs:
        if income <= lower:
            break
        band_end = income if upper is None else min(income, upper)
        tax += (band_end - lower) * rate
        if upper is None:
            break
        lower = upper
    return tax


def _compute_surcharge(
    income: Decimal,
    tax_after_rebate: Decimal,
    slabs: tuple,
    bands: tuple,
) -> tuple:
    rate = _ZERO
    threshold = None
    lower_rate = _ZERO
    prev_upper = None
    prev_rate = _ZERO

    for upper, band_rate in bands:
        if upper is None or income <= upper:
            rate = band_rate
            threshold = prev_upper
            lower_rate = prev_rate
            break
        prev_upper = upper
        prev_rate = band_rate

    raw_surcharge = tax_after_rebate * rate
    relief = _ZERO
    if threshold is not None and rate > _ZERO:
        tax_at_threshold = _compute_slab_tax(threshold, slabs)
        total_at_threshold = tax_at_threshold * (Decimal("1") + lower_rate)
        cap = total_at_threshold + (income - threshold)
        total_before_relief = tax_after_rebate + raw_surcharge
        if total_before_relief > cap:
            relief = total_before_relief - cap

    return raw_surcharge, relief


def _finalize_regime(
    taxable_income: Decimal,
    slabs: tuple,
    slabs_clause: str,
    surcharge_bands: tuple,
    surcharge_clause: str,
    is_new: bool,
    lines: list,
) -> dict:
    slab_tax = _compute_slab_tax(taxable_income, slabs)
    if slab_tax > _ZERO:
        lines.append(("Slab tax", _drop_paise(slab_tax), slabs_clause))

    rebate = _ZERO
    if is_new:
        if taxable_income <= _NEW_REBATE_LIMIT:
            rebate = min(slab_tax, _NEW_REBATE_CAP)
            if rebate > _ZERO:
                lines.append(("Rebate", -_drop_paise(rebate), _CLAUSE_87A))
        else:
            excess_income = taxable_income - _NEW_REBATE_LIMIT
            if slab_tax > excess_income:
                rebate = slab_tax - excess_income
                if rebate > _ZERO:
                    lines.append(("Rebate (marginal relief)", -_drop_paise(rebate), _CLAUSE_87A))
    else:
        if taxable_income <= _OLD_REBATE_LIMIT:
            rebate = min(slab_tax, _OLD_REBATE_CAP)
            if rebate > _ZERO:
                lines.append(("Rebate", -_drop_paise(rebate), _CLAUSE_87A))

    tax_after_rebate = slab_tax - rebate
    raw_surcharge, surcharge_relief = _compute_surcharge(
        taxable_income,
        tax_after_rebate,
        slabs,
        surcharge_bands,
    )
    if raw_surcharge > _ZERO:
        lines.append(("Surcharge", _drop_paise(raw_surcharge), surcharge_clause))
    if surcharge_relief > _ZERO:
        lines.append(("Surcharge marginal relief", -_drop_paise(surcharge_relief), surcharge_clause))

    surcharge = raw_surcharge - surcharge_relief
    cess = (tax_after_rebate + surcharge) * _CESS_RATE
    if cess > _ZERO:
        lines.append(("Health and education cess", _drop_paise(cess), _CLAUSE_CESS))

    taxable_income_out = _drop_paise(taxable_income)
    slab_tax_out = _drop_paise(slab_tax)
    rebate_out = _drop_paise(rebate)
    surcharge_out = _drop_paise(surcharge)
    cess_out = _drop_paise(cess)
    total_tax_out = slab_tax_out - rebate_out + surcharge_out + cess_out

    return {
        "taxable_income": taxable_income_out,
        "slab_tax": slab_tax_out,
        "rebate": rebate_out,
        "surcharge": surcharge_out,
        "cess": cess_out,
        "total_tax": total_tax_out,
        "lines": lines,
    }


def _compute_old(t: dict) -> dict:
    lines = []
    remaining = max(_ZERO, Decimal(t["gross_salary"]))
    if remaining > _ZERO:
        lines.append(("Gross salary", _drop_paise(remaining), "Gross salary"))

    hra_exemption = _compute_hra_exemption(t)
    remaining = _apply_deduction(remaining, hra_exemption, "HRA exemption", _CLAUSE_HRA, lines)

    std_ded = min(_STD_DED_OLD, remaining)
    remaining = _apply_deduction(remaining, std_ded, "Standard deduction", _CLAUSE_STD_DED, lines)

    home_loan = min(max(_ZERO, Decimal(t["home_loan_interest"])), _HOME_LOAN_INTEREST_CAP)
    remaining = _apply_deduction(remaining, home_loan, "Home-loan interest", _CLAUSE_HOME_LOAN, lines)

    sec80c = min(max(_ZERO, Decimal(t["sec80c"])), _SEC_80C_CAP)
    remaining = _apply_deduction(remaining, sec80c, "Section 80C", _CLAUSE_80C, lines)

    nps = min(max(_ZERO, Decimal(t["nps_80ccd1b"])), _SEC_80CCD1B_CAP)
    remaining = _apply_deduction(remaining, nps, "Section 80CCD(1B)", _CLAUSE_80CCD1B, lines)

    age = t["age"]
    self_cap = _SEC_80D_SELF_SENIOR_CAP if age >= _SENIOR_AGE else _SEC_80D_SELF_CAP
    health_self = min(max(_ZERO, Decimal(t["health_self"])), self_cap)
    remaining = _apply_deduction(remaining, health_self, "Section 80D (self and family)", _CLAUSE_80D, lines)

    parents_cap = _SEC_80D_PARENTS_SENIOR_CAP if t["parents_senior"] else _SEC_80D_PARENTS_CAP
    health_parents = min(max(_ZERO, Decimal(t["health_parents"])), parents_cap)
    remaining = _apply_deduction(remaining, health_parents, "Section 80D (parents)", _CLAUSE_80D, lines)

    return _finalize_regime(
        taxable_income=remaining,
        slabs=_old_slabs_for_age(age),
        slabs_clause=_CLAUSE_OLD_SLABS,
        surcharge_bands=_OLD_SURCHARGE_BANDS,
        surcharge_clause=_CLAUSE_OLD_SURCHARGE,
        is_new=False,
        lines=lines,
    )


def _compute_new(t: dict) -> dict:
    lines = []
    remaining = max(_ZERO, Decimal(t["gross_salary"]))
    if remaining > _ZERO:
        lines.append(("Gross salary", _drop_paise(remaining), "Gross salary"))

    std_ded = min(_STD_DED_NEW, remaining)
    remaining = _apply_deduction(remaining, std_ded, "Standard deduction", _CLAUSE_STD_DED, lines)

    return _finalize_regime(
        taxable_income=remaining,
        slabs=_NEW_SLABS,
        slabs_clause=_CLAUSE_NEW_SLABS,
        surcharge_bands=_NEW_SURCHARGE_BANDS,
        surcharge_clause=_CLAUSE_NEW_SURCHARGE,
        is_new=True,
        lines=lines,
    )


def compute(t: dict) -> dict:
    return {
        "old": _compute_old(t),
        "new": _compute_new(t),
    }
