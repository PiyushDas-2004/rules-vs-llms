"""What every detector returns, and the safe parsing helpers they share."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class Finding:
    """`rows` are flagged positions (None for a whole-batch alert); `message` explains the alert."""
    alert: bool
    rows: np.ndarray | None = None
    message: str = ""


NONE = Finding(False, np.array([], dtype=int))


def from_mask(mask, message: str, b: pd.DataFrame | None = None, show: tuple[str, ...] = ()) -> Finding:
    """Flag the rows in `mask`. `show` names columns to quote from the first one, so the fault can be seen."""
    rows = np.flatnonzero(np.asarray(mask, dtype=bool))
    if not len(rows):
        return NONE
    shown = ", ".join(f"{c} = {str(b[c].iloc[rows[0]])[:70]}" for c in show if c in b) if b is not None else ""
    return Finding(True, rows, f"{len(rows)} rows: {message}" + (f". For example row {rows[0]}: {shown}" if shown else ""))


def col(b: pd.DataFrame, name: str) -> pd.Series:
    """The column, or blanks if a broken batch lacks it, so one fault never crashes other checks."""
    return b[name] if name in b else pd.Series([""] * len(b), index=b.index, dtype=object)


def dates(b: pd.DataFrame, name: str) -> pd.Series:
    return pd.to_datetime(col(b, name), format="%Y-%m-%dT%H:%M:%S.%f", errors="coerce")


def numbers(b: pd.DataFrame, name: str) -> pd.Series:
    return pd.to_numeric(col(b, name), errors="coerce")


def text(b: pd.DataFrame, name: str) -> pd.Series:
    return col(b, name).fillna("").astype(str)
