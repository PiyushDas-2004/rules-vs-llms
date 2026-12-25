"""Read Indian money amounts ("12,00,000", "18.5 lakh", "50k", "pachaas hazaar") by rule."""
from __future__ import annotations

import re
from decimal import Decimal

UNITS = {"k": 1_000, "thousand": 1_000, "hazaar": 1_000, "hazar": 1_000, "l": 100_000, "lac": 100_000, "lacs": 100_000,
         "lakh": 100_000, "lakhs": 100_000, "lpa": 100_000, "cr": 10_000_000, "crore": 10_000_000, "crores": 10_000_000}
WORDS = {"ek": 1, "do": 2, "teen": 3, "chaar": 4, "paanch": 5, "chhe": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10,
         "gyarah": 11, "barah": 12, "terah": 13, "chaudah": 14, "pandrah": 15, "solah": 16, "satrah": 17, "atharah": 18,
         "unnees": 19, "bees": 20, "pachees": 25, "tees": 30, "chaalis": 40, "pachaas": 50, "saath": 60, "sattar": 70,
         "assi": 80, "nabbe": 90, "sau": 100}
AMOUNT = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?|" + "|".join(WORDS) + r")\s*("
                    + "|".join(sorted(UNITS, key=len, reverse=True)) + r")?(?![a-z\d])", re.I)


def amounts_in(text: str) -> list[int]:
    found = []
    for number, unit in AMOUNT.findall(text):
        n = Decimal(WORDS[number.lower()]) if number.lower() in WORDS else Decimal(number.replace(",", ""))
        found.append(int(n * UNITS.get(unit.lower(), 1)))
    return found
