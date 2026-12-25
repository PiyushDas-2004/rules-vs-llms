"""Move cases to and from the Income Tax Department's calculator page.

The page has no public API, so the cases are typed into its Advance Calculator by a script
in the browser. A checksum on each side proves nothing changed in transit.

  python project_a/tests/official_io.py export            -> compact input string + checksum
  python project_a/tests/official_io.py import 2024-25 F  -> check F and save official_2024_25.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
DATA = Path(__file__).resolve().parents[1] / "data"


def checksum(text: str) -> int:
    h = 7
    for ch in text:
        h = (h * 31 + ord(ch)) % 1_000_000_007
    return h


def hra_by_hand(i: dict) -> int:
    """Rule 2A written out again on purpose, so the engine's HRA code is checked by other code."""
    if not i.get("rent_paid") or not i.get("hra_received"):
        return 0
    a = i["hra_received"]
    b = i["rent_paid"] - i["basic_da"] / 10
    c = i["basic_da"] * (0.5 if i.get("metro") else 0.4)
    return max(0, int(min(a, b, c) + 1e-6))


def official_row(i: dict) -> list[int]:
    """Values as typed into the page. It rejects amounts above a cap, so caps are applied first."""
    self_cap = 50_000 if i["age"] >= 60 else 25_000
    parent_cap = 50_000 if i.get("parents_senior") else 25_000
    band = 2 if i["age"] >= 80 else 1 if i["age"] >= 60 else 0
    return [band, i["gross_salary"], hra_by_hand(i), min(i.get("home_loan_interest", 0), 200_000),
            min(i.get("sec80c", 0), 150_000), min(i.get("nps_80ccd1b", 0), 50_000),
            min(i.get("health_self", 0), self_cap) + min(i.get("health_parents", 0), parent_cap)]


def compact(row: list[int]) -> str:
    row = list(row)
    while len(row) > 2 and row[-1] == 0:
        row.pop()
    return ",".join(map(str, row))


def main() -> None:
    cases = json.loads((DATA / "cases.json").read_text(encoding="utf-8"))
    if sys.argv[1] == "export":
        text = ";".join(compact(official_row(c["input"])) for c in cases)
        print(text)
        print("checksum", checksum(text), "cases", len(cases))
        return
    fy, path = sys.argv[2], Path(sys.argv[3])
    body, want = path.read_text(encoding="utf-8").strip().rsplit("#", 1)
    if checksum(body) != int(want):
        sys.exit(f"checksum mismatch: {checksum(body)} != {want}")
    pairs = [p.split(",") for p in body.split(";")]
    assert len(pairs) == len(cases), (len(pairs), len(cases))
    out = {c["id"]: {"old": int(float(o)), "new": int(float(n))} for c, (o, n) in zip(cases, pairs)}
    target = DATA / f"official_{fy.replace('-', '_')}.json"
    target.write_text(json.dumps(out, indent=0), encoding="utf-8")
    print("saved", len(out), "->", target.name)


if __name__ == "__main__":
    main()
