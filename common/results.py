"""Saving results, and honest error bars on small samples."""
from __future__ import annotations

import json
from math import sqrt
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[1] / "results"

# Our own code costs CPU time, not tokens. Assumed price of one cloud CPU core for an hour.
USD_PER_CPU_HOUR = 0.05


def save(name: str, data) -> None:
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / f"{name}.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


def load(name: str):
    return json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))


def wilson(hits: int, n: int) -> list[float]:
    """95% interval for a rate. 30 out of 30 is not proof of 100%: it means "at least 89%"."""
    if not n:
        return [0.0, 1.0]
    z, p = 1.96, hits / n
    mid, half = p + z * z / (2 * n), z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round(max(0.0, (mid - half) / (1 + z * z / n)), 4), round(min(1.0, (mid + half) / (1 + z * z / n)), 4)]


def cpu_usd(seconds: float) -> float:
    return seconds / 3600 * USD_PER_CPU_HOUR
