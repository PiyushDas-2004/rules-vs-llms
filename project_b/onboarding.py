"""A new customer sends the same kind of data under other column names. Who can map it to our schema?

Three made-up customers: one abbreviates, one writes Spanish, one uses codes. Their formats differ
from ours too, and each sends two columns we do not use. Three ways of mapping: similar names,
similar content, and one LLM call.
"""
from __future__ import annotations

import json
import sys
from difflib import SequenceMatcher

import numpy as np
import pandas as pd
from pydantic import BaseModel

from common.llm import LiveCallNeeded, ask
from common.results import save
from project_b.batches import batch, split
from project_b.detectors.llm_review import MODEL
from project_b.detectors.stats import Stats, profile

OURS = {"unique_key": "id of the request", "created_date": "when it was opened", "closed_date": "when it was closed",
        "agency": "short code of the department", "complaint_type": "main category", "descriptor": "detail of the category",
        "incident_zip": "postal code", "incident_address": "street address", "borough": "district of the city",
        "latitude": "latitude", "longitude": "longitude", "status": "state of the request",
        "resolution_description": "text about the outcome"}
CUSTOMERS = {
    "abbreviated": ["req_id", "opn_ts", "cls_ts", "dept_cd", "cat", "sub_cat", "zip5", "addr_ln_1", "boro", "lat", "lng", "st_cd", "res_txt"],
    "spanish": ["numero_caso", "fecha_apertura", "fecha_cierre", "dependencia", "tipo_queja", "detalle", "codigo_postal", "direccion",
                "distrito", "latitud", "longitud", "estado", "resultado"],
    "coded": [f"F{i:02d}" for i in (7, 3, 11, 1, 9, 4, 12, 6, 2, 13, 5, 10, 8)],
}


class Pair(BaseModel):
    theirs: str
    ours: str


class Mapping(BaseModel):
    pairs: list[Pair]


PROMPT = """A new customer sends service requests under their own column names. Match each of their columns to one of ours.
Use "" for a column of theirs that has no counterpart. Use each of our columns at most once.

Our columns:
{ours}

Their columns, each with three values:
{theirs}"""


def restyle(d: pd.DataFrame) -> pd.DataFrame:
    """The customer's own formats. With ours, matching by content would be too easy."""
    day_first = lambda s: pd.to_datetime(s, errors="coerce").dt.strftime("%d.%m.%Y %H:%M").fillna("")
    return d.assign(unique_key="SR-" + d.unique_key.astype(str), created_date=day_first(d.created_date), closed_date=day_first(d.closed_date),
                    agency=d.agency_name, incident_zip=d.incident_zip + "-0000", borough=d.borough.str.title(), status=d.status.str[:1],
                    latitude=d.latitude.round(3), longitude=d.longitude.round(3))


def feed(d: pd.DataFrame, names: list[str]) -> tuple[pd.DataFrame, dict[str, str]]:
    """The customer's version of a batch, and the right answer: their column -> ours, "" if it has none."""
    truth = dict(zip(names, OURS)) | {"etl_run": "", "acct_rep": ""}
    out = restyle(d)[list(OURS)].set_axis(names, axis=1).assign(etl_run=20250101, acct_rep="J. Doe")
    return out[sorted(out)], {c: truth[c] for c in sorted(out)}


def best_pairs(score: pd.DataFrame, least: float) -> dict[str, str]:
    """Take the best remaining pair again and again; whatever scores below `least` stays unmapped."""
    out = dict.fromkeys(score.index, "")
    while score.size and score.max(axis=None) >= least:
        theirs, ours = score.stack().idxmax()
        out[theirs] = ours
        score = score.drop(index=theirs, columns=ours)
    return out


def by_name(b: pd.DataFrame, stats: Stats) -> dict[str, str]:
    return best_pairs(pd.DataFrame({o: {t: SequenceMatcher(None, t.lower(), o).ratio() for t in b} for o in OURS}), 0.5)


def by_content(b: pd.DataFrame, stats: Stats) -> dict[str, str]:
    gap = lambda t, o: float(np.abs((profile(b[t]) - stats.profiles[o]) / stats.spread[o]).max())
    return best_pairs(pd.DataFrame({o: {t: -gap(t, o) for t in b} for o in OURS}), -15)


def by_llm(b: pd.DataFrame, stats: Stats) -> dict[str, str]:
    theirs = "\n".join(f"- {c}: {json.dumps([str(v)[:60] for v in b[c].replace('', np.nan).dropna().unique()[:3]], ensure_ascii=False)}" for c in b)
    reply = ask("b_onboarding", PROMPT.format(ours="\n".join(f"- {c}: {m}" for c, m in OURS.items()), theirs=theirs), Mapping, model=MODEL)
    answer = reply.parse(Mapping)
    by_llm.usd.append(reply.usd)
    return dict.fromkeys(b, "") | {p.theirs: p.ours for p in (answer.pairs if answer else [])}


by_llm.usd = []


def main() -> bool:
    ref, clean, _ = split()
    stats, out = Stats(ref), {}
    for name, method in (("names", by_name), ("content", by_content), ("llm", by_llm)):
        try:
            for i, (customer, columns) in enumerate(CUSTOMERS.items()):
                b, truth = feed(batch(clean, 10 + i), columns)
                got = method(b, stats)
                wrong = {t: got.get(t, "") for t, o in truth.items() if got.get(t, "") != o}
                out.setdefault(name, {})[customer] = {"right": len(truth) - len(wrong), "of": len(truth), "wrong": wrong}
                print(f"{name:8s} {customer:12s} {len(truth) - len(wrong)} of {len(truth)} right", wrong or "")
        except LiveCallNeeded as err:
            out[name] = {"not_run": str(err)}
            print(f"{name}: NOT RUN ({err})")
    if by_llm.usd:
        out["llm_usd_per_customer"] = float(np.mean(by_llm.usd))
    save("b_onboarding", out)
    return "not_run" not in out["llm"]


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
