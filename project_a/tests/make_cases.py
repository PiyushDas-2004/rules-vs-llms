"""Write data/cases.json: 220+ inputs placed on and around every threshold.

The expected tax is NOT computed here. It comes from the Income Tax Department's own
calculator (see data/official_*.json), so the suite never marks our engine against itself.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "data" / "cases.json"
STD_OLD, STD_NEW = 50_000, 75_000


def build() -> list[dict]:
    cases: list[dict] = []

    def add(category: str, **inp) -> None:
        cases.append({"id": f"C{len(cases) + 1:03d}", "category": category, "input": inp})

    # 1. New-regime slab edges and the rebate cliff: 100 below, on, 100 above.
    for edge in (300_000, 700_000, 1_000_000, 1_200_000, 1_500_000):
        for d in (-100, 0, 100):
            add("new_slab_edge", age=35, gross_salary=edge + STD_NEW + d)
    # 2. Slab edges that only exist after the FY 2025-26 change.
    for edge in (400_000, 800_000, 1_600_000, 2_000_000, 2_400_000):
        for d in (-100, 0, 100):
            add("new_slab_edge_2025", age=35, gross_salary=edge + STD_NEW + d)
    # 3. Old-regime slab edges for all three age groups.
    for age in (35, 65, 82):
        for edge in (250_000, 300_000, 500_000, 1_000_000):
            for d in (-100, 0, 100):
                add("old_slab_edge", age=age, gross_salary=edge + STD_OLD + d)
    # 4. Ages where the slab table changes.
    for age in (59, 60, 79, 80):
        add("age_edge", age=age, gross_salary=900_000)
    # 5. Marginal relief on the s.87A rebate, both years, inside and past the relief zone.
    for income in (705_000, 710_000, 720_000, 722_200, 722_300, 730_000,
                   1_205_000, 1_210_000, 1_250_000, 1_270_500, 1_270_600, 1_280_000):
        add("rebate_relief", age=40, gross_salary=income + STD_NEW)
    # 6. Surcharge thresholds and marginal relief, both regimes.
    for edge in (5_000_000, 10_000_000, 20_000_000, 50_000_000):
        for std in (STD_OLD, STD_NEW):
            for d in (0, 100, 10_000, 150_000, 1_500_000):
                add("surcharge_edge", age=45, gross_salary=edge + std + d)
    # 7. Each deduction below, on and above its cap.
    base = dict(age=40, gross_salary=1_800_000)
    for v in (100_000, 150_000, 150_001, 300_000):
        add("cap_80c", **base, sec80c=v)
    for v in (30_000, 50_000, 50_001, 90_000):
        add("cap_nps", **base, nps_80ccd1b=v)
    for v in (20_000, 25_000, 25_001, 60_000):
        add("cap_80d_self", **base, health_self=v)
        add("cap_80d_self_senior", age=62, gross_salary=1_800_000, health_self=v)
        add("cap_80d_parents", **base, health_parents=v, parents_senior=False)
        add("cap_80d_parents_senior", **base, health_parents=v, parents_senior=True)
    for v in (150_000, 200_000, 200_001, 350_000):
        add("cap_home_loan", **base, home_loan_interest=v)
    # 8. HRA: each of the three limits binding, plus the zero cases.
    hra = dict(age=30, gross_salary=1_500_000, basic_da=700_000)
    for metro in (True, False):
        add("hra_received_binds", **hra, hra_received=150_000, rent_paid=400_000, metro=metro)
        add("hra_rent_binds", **hra, hra_received=350_000, rent_paid=240_000, metro=metro)
        add("hra_percent_binds", **hra, hra_received=400_000, rent_paid=600_000, metro=metro)
        add("hra_rent_below_10pc", **hra, hra_received=300_000, rent_paid=60_000, metro=metro)
        add("hra_no_rent", **hra, hra_received=300_000, rent_paid=0, metro=metro)
    # 9. Deductions larger than the income left.
    for salary in (0, 40_000, 200_000, 420_000):
        add("deductions_exceed_income", age=30, gross_salary=salary, sec80c=150_000,
            home_loan_interest=200_000, nps_80ccd1b=50_000)
    # 10. Odd rupees, to pin down how paise are dropped.
    for salary in (1_275_119, 1_285_004, 1_285_005, 785_015, 1_105_005, 550_013):
        add("paise", age=33, gross_salary=salary)
    # 11. Realistic mixes, fixed seed.
    rng = random.Random(311)
    while len(cases) < 232:
        gross = rng.randrange(400_000, 9_000_000, 500)
        basic = int(gross * rng.choice((0.4, 0.5))) // 100 * 100
        got_hra = rng.random() < 0.6
        add("realistic_mix", age=rng.choice((24, 31, 38, 47, 55, 61, 68, 81)), gross_salary=gross,
            basic_da=basic, hra_received=basic * 4 // 10 if got_hra else 0,
            rent_paid=rng.randrange(120_000, 900_000, 1000) if got_hra else 0,
            metro=rng.random() < 0.5, sec80c=rng.randrange(0, 220_000, 500),
            nps_80ccd1b=rng.choice((0, 0, 25_000, 50_000, 70_000)),
            health_self=rng.choice((0, 12_000, 25_000, 32_000, 55_000)),
            health_parents=rng.choice((0, 0, 24_000, 48_000, 65_000)), parents_senior=rng.random() < 0.6,
            home_loan_interest=rng.choice((0, 0, 0, 120_000, 200_000, 340_000)))
    return cases


if __name__ == "__main__":
    cases = build()
    OUT.write_text(json.dumps(cases, indent=1), encoding="utf-8")
    print(len(cases), "cases ->", OUT.name)
