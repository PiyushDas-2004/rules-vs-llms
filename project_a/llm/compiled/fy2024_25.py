"""Written by gemini-helium from llm/law/fy2024_25.md, then corrected: see REVIEW.md."""
from decimal import Decimal

_ZERO = Decimal(0)

# Standard deduction
OLD_STD_DEDUCTION = Decimal(50000)  # Section 16(ia)
NEW_STD_DEDUCTION = Decimal(75000)  # Section 16(ia)

# HRA exemption
HRA_RENT_THRESHOLD_RATE = Decimal("0.10")  # Section 10(13A) with Rule 2A
HRA_METRO_RATE = Decimal("0.50")  # Section 10(13A) with Rule 2A
HRA_NON_METRO_RATE = Decimal("0.40")  # Section 10(13A) with Rule 2A

# Home-loan interest, self-occupied house
HOME_LOAN_INTEREST_CAP = Decimal(200000)  # Section 24(b) with section 71(3A)

# Chapter VI-A deductions
SEC_80C_CAP = Decimal(150000)  # Section 80C (with 80CCE)
SEC_80CCD1B_CAP = Decimal(50000)  # Section 80CCD(1B)
SEC_80D_SELF_CAP = Decimal(25000)  # Section 80D
SEC_80D_SELF_SENIOR_CAP = Decimal(50000)  # Section 80D
SEC_80D_PARENTS_CAP = Decimal(25000)  # Section 80D
SEC_80D_PARENTS_SENIOR_CAP = Decimal(50000)  # Section 80D

# Age thresholds
SENIOR_AGE = 60  # Section 80D; Finance Act 2025, First Schedule, Part I, Paragraph A
SUPER_SENIOR_AGE = 80  # Finance Act 2025, First Schedule, Part I, Paragraph A

# Old regime slab rates
OLD_SLABS_BELOW_60 = (
    (Decimal(250000), Decimal("0")),  # Finance Act 2025, First Schedule, Part I, Paragraph A
    (Decimal(500000), Decimal("0.05")),  # Finance Act 2025, First Schedule, Part I, Paragraph A
    (Decimal(1000000), Decimal("0.20")),  # Finance Act 2025, First Schedule, Part I, Paragraph A
    (None, Decimal("0.30")),  # Finance Act 2025, First Schedule, Part I, Paragraph A
)
OLD_SLABS_60_TO_79 = (
    (Decimal(300000), Decimal("0")),  # Finance Act 2025, First Schedule, Part I, Paragraph A
    (Decimal(500000), Decimal("0.05")),  # Finance Act 2025, First Schedule, Part I, Paragraph A
    (Decimal(1000000), Decimal("0.20")),  # Finance Act 2025, First Schedule, Part I, Paragraph A
    (None, Decimal("0.30")),  # Finance Act 2025, First Schedule, Part I, Paragraph A
)
OLD_SLABS_80_PLUS = (
    (Decimal(500000), Decimal("0")),  # Finance Act 2025, First Schedule, Part I, Paragraph A
    (Decimal(1000000), Decimal("0.20")),  # Finance Act 2025, First Schedule, Part I, Paragraph A
    (None, Decimal("0.30")),  # Finance Act 2025, First Schedule, Part I, Paragraph A
)

# New regime slab rates
NEW_SLABS = (
    (Decimal(300000), Decimal("0")),  # Section 115BAC(1A)(ii)
    (Decimal(700000), Decimal("0.05")),  # Section 115BAC(1A)(ii)
    (Decimal(1000000), Decimal("0.10")),  # Section 115BAC(1A)(ii)
    (Decimal(1200000), Decimal("0.15")),  # Section 115BAC(1A)(ii)
    (Decimal(1500000), Decimal("0.20")),  # Section 115BAC(1A)(ii)
    (None, Decimal("0.30")),  # Section 115BAC(1A)(ii)
)

# Rebate limits and caps
OLD_REBATE_INCOME_LIMIT = Decimal(500000)  # Section 87A
OLD_REBATE_CAP = Decimal(12500)  # Section 87A
NEW_REBATE_INCOME_LIMIT = Decimal(700000)  # Section 87A
NEW_REBATE_CAP = Decimal(25000)  # Section 87A

# Surcharge thresholds and rates
SURCHARGE_T1 = Decimal(5000000)  # Finance Act 2025, First Schedule, Part I / section 2(3)
SURCHARGE_T2 = Decimal(10000000)  # Finance Act 2025, First Schedule, Part I / section 2(3)
SURCHARGE_T3 = Decimal(20000000)  # Finance Act 2025, First Schedule, Part I / section 2(3)
SURCHARGE_T4 = Decimal(50000000)  # Finance Act 2025, First Schedule, Part I / section 2(3)
SURCHARGE_R0 = Decimal("0")  # Finance Act 2025, First Schedule, Part I / section 2(3)
SURCHARGE_R1 = Decimal("0.10")  # Finance Act 2025, First Schedule, Part I / section 2(3)
SURCHARGE_R2 = Decimal("0.15")  # Finance Act 2025, First Schedule, Part I / section 2(3)
SURCHARGE_R3 = Decimal("0.25")  # Finance Act 2025, First Schedule, Part I / section 2(3)
SURCHARGE_R4_OLD = Decimal("0.37")  # Finance Act 2025, First Schedule, Part I
SURCHARGE_R4_NEW = Decimal("0.25")  # Finance Act 2025, section 2(3)

OLD_SURCHARGE_BANDS = (
    (SURCHARGE_T1, SURCHARGE_R1),  # Finance Act 2025, First Schedule, Part I
    (SURCHARGE_T2, SURCHARGE_R2),  # Finance Act 2025, First Schedule, Part I
    (SURCHARGE_T3, SURCHARGE_R3),  # Finance Act 2025, First Schedule, Part I
    (SURCHARGE_T4, SURCHARGE_R4_OLD),  # Finance Act 2025, First Schedule, Part I
)
NEW_SURCHARGE_BANDS = (
    (SURCHARGE_T1, SURCHARGE_R1),  # Finance Act 2025, section 2(3)
    (SURCHARGE_T2, SURCHARGE_R2),  # Finance Act 2025, section 2(3)
    (SURCHARGE_T3, SURCHARGE_R3),  # Finance Act 2025, section 2(3)
    (SURCHARGE_T4, SURCHARGE_R4_NEW),  # Finance Act 2025, section 2(3)
)

# Health and education cess
CESS_RATE = Decimal("0.04")  # Finance Act 2025, section 2(11)


def _drop_paise(amount: Decimal) -> int:
    return int(amount)


def _apply_deduction(
    income: Decimal,
    amount: Decimal,
    label: str,
    clause: str,
    lines: list,
) -> Decimal:
    deduction = min(income, max(_ZERO, amount))
    if deduction > _ZERO:
        income -= deduction
        reported = _drop_paise(deduction)
        if reported > 0:
            lines.append((label, reported, clause))
    return income


def _calc_hra_exemption(
    basic_da: Decimal,
    hra_received: Decimal,
    rent_paid: Decimal,
    metro: bool,
) -> Decimal:
    if rent_paid <= _ZERO:
        return _ZERO
    excess_rent = max(_ZERO, rent_paid - basic_da * HRA_RENT_THRESHOLD_RATE)
    pct_cap = basic_da * (HRA_METRO_RATE if metro else HRA_NON_METRO_RATE)
    # Corrected: paise dropped, as the department's HRA calculator does. The rule text had not said so.
    return Decimal(_drop_paise(max(_ZERO, min(hra_received, excess_rent, pct_cap))))


def _old_slabs_for_age(age: int) -> tuple:
    if age >= SUPER_SENIOR_AGE:
        return OLD_SLABS_80_PLUS
    if age >= SENIOR_AGE:
        return OLD_SLABS_60_TO_79
    return OLD_SLABS_BELOW_60


def _calc_slab_tax(income: Decimal, slabs: tuple) -> Decimal:
    tax = _ZERO
    lower = _ZERO
    for upper, rate in slabs:
        if income <= lower:
            break
        band_top = income if upper is None else min(income, upper)
        tax += (band_top - lower) * rate
        if upper is None:
            break
        lower = upper
    return tax


def _calc_rebate(
    income: Decimal,
    slab_tax: Decimal,
    is_new: bool,
) -> tuple:
    if not is_new:
        if income <= OLD_REBATE_INCOME_LIMIT:
            return min(slab_tax, OLD_REBATE_CAP), False
        return _ZERO, False
    if income <= NEW_REBATE_INCOME_LIMIT:
        return min(slab_tax, NEW_REBATE_CAP), False
    excess_income = income - NEW_REBATE_INCOME_LIMIT
    if slab_tax > excess_income:
        return slab_tax - excess_income, True
    return _ZERO, False


def _calc_surcharge(
    income: Decimal,
    tax_after_rebate: Decimal,
    slabs: tuple,
    bands: tuple,
) -> tuple:
    threshold = None
    rate = SURCHARGE_R0
    prev_rate = SURCHARGE_R0
    running_prev = SURCHARGE_R0
    for band_threshold, band_rate in bands:
        if income > band_threshold:
            threshold = band_threshold
            rate = band_rate
            prev_rate = running_prev
        running_prev = band_rate
    if rate == SURCHARGE_R0 or tax_after_rebate <= _ZERO:
        return _ZERO, SURCHARGE_R0, False
    raw_surcharge = tax_after_rebate * rate
    tax_at_threshold = _calc_slab_tax(threshold, slabs)
    surcharge_at_threshold = tax_at_threshold * prev_rate
    max_tax_plus_surcharge = tax_at_threshold + surcharge_at_threshold + (income - threshold)
    if tax_after_rebate + raw_surcharge > max_tax_plus_surcharge:
        return max(_ZERO, max_tax_plus_surcharge - tax_after_rebate), rate, True
    return raw_surcharge, rate, False


def _compute_regime(t: dict, is_new: bool) -> dict:
    age = t["age"]
    gross_salary = max(_ZERO, Decimal(t["gross_salary"]))
    income = gross_salary
    lines: list = []

    if is_new:
        income = _apply_deduction(
            income,
            min(NEW_STD_DEDUCTION, gross_salary),
            "Standard deduction",
            "Section 16(ia)",
            lines,
        )
        slabs = NEW_SLABS
        slab_clause = "Section 115BAC(1A)(ii)"
        surcharge_bands = NEW_SURCHARGE_BANDS
        surcharge_clause = "Finance Act 2025, section 2(3)"
    else:
        hra_exemption = _calc_hra_exemption(
            Decimal(t["basic_da"]),
            Decimal(t["hra_received"]),
            Decimal(t["rent_paid"]),
            bool(t["metro"]),
        )
        income = _apply_deduction(
            income,
            hra_exemption,
            "HRA exemption",
            "Section 10(13A) with Rule 2A",
            lines,
        )
        income = _apply_deduction(
            income,
            min(OLD_STD_DEDUCTION, gross_salary),
            "Standard deduction",
            "Section 16(ia)",
            lines,
        )
        income = _apply_deduction(
            income,
            min(Decimal(t["home_loan_interest"]), HOME_LOAN_INTEREST_CAP),
            "Home-loan interest (self-occupied)",
            "Section 24(b) with section 71(3A)",
            lines,
        )
        income = _apply_deduction(
            income,
            min(Decimal(t["sec80c"]), SEC_80C_CAP),
            "Section 80C deduction",
            "Section 80C (with 80CCE)",
            lines,
        )
        income = _apply_deduction(
            income,
            min(Decimal(t["nps_80ccd1b"]), SEC_80CCD1B_CAP),
            "NPS contribution",
            "Section 80CCD(1B)",
            lines,
        )
        self_cap = SEC_80D_SELF_SENIOR_CAP if age >= SENIOR_AGE else SEC_80D_SELF_CAP
        income = _apply_deduction(
            income,
            min(Decimal(t["health_self"]), self_cap),
            "Health insurance (self and family)",
            "Section 80D",
            lines,
        )
        parents_cap = (
            SEC_80D_PARENTS_SENIOR_CAP if t["parents_senior"] else SEC_80D_PARENTS_CAP
        )
        income = _apply_deduction(
            income,
            min(Decimal(t["health_parents"]), parents_cap),
            "Health insurance (parents)",
            "Section 80D",
            lines,
        )
        slabs = _old_slabs_for_age(age)
        slab_clause = "Finance Act 2025, First Schedule, Part I, Paragraph A"
        surcharge_bands = OLD_SURCHARGE_BANDS
        surcharge_clause = "Finance Act 2025, First Schedule, Part I"

    slab_tax_exact = _calc_slab_tax(income, slabs)
    rebate_exact, rebate_marginal = _calc_rebate(income, slab_tax_exact, is_new)
    tax_after_rebate = slab_tax_exact - rebate_exact
    surcharge_exact, surcharge_rate, surcharge_marginal = _calc_surcharge(
        income, tax_after_rebate, slabs, surcharge_bands
    )
    cess_exact = (tax_after_rebate + surcharge_exact) * CESS_RATE

    taxable_income = _drop_paise(income)
    slab_tax = _drop_paise(slab_tax_exact)
    rebate = _drop_paise(rebate_exact)
    surcharge = _drop_paise(surcharge_exact)
    cess = _drop_paise(cess_exact)
    total_tax = slab_tax - rebate + surcharge + cess

    if slab_tax > 0:
        lines.append(("Slab tax", slab_tax, slab_clause))
    if rebate > 0:
        label = "Rebate (marginal relief)" if rebate_marginal else "Rebate"
        lines.append((label, rebate, "Section 87A"))
    if surcharge > 0:
        rate_pct = int(surcharge_rate * 100)
        if surcharge_marginal:
            label = f"Surcharge ({rate_pct}%, after marginal relief)"
        else:
            label = f"Surcharge ({rate_pct}%)"
        lines.append((label, surcharge, surcharge_clause))
    if cess > 0:
        lines.append(("Health and education cess", cess, "Finance Act 2025, section 2(11)"))

    return {
        "taxable_income": taxable_income,
        "slab_tax": slab_tax,
        "rebate": rebate,
        "surcharge": surcharge,
        "cess": cess,
        "total_tax": total_tax,
        "lines": lines,
    }


def compute(t: dict) -> dict:
    return {
        "old": _compute_regime(t, is_new=False),
        "new": _compute_regime(t, is_new=True),
    }
