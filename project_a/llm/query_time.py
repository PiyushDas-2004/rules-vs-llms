"""Implementation (b): the LLM reads the law and does the sums on every request."""
from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel

from common.llm import Reply, ask
from project_a.schema import TaxInput

LAW = Path(__file__).parent / "law"


class LlmLine(BaseModel):
    label: str
    amount: float
    clause: str


class LlmRegime(BaseModel):
    lines: list[LlmLine]  # first, so that the model works step by step before it states the totals
    taxable_income: int
    slab_tax: int
    rebate: int
    surcharge: int
    cess: int
    total_tax: int


class LlmAnswer(BaseModel):
    old: LlmRegime
    new: LlmRegime
    warning: str


PROMPT = """You calculate Indian income tax. Use only the rules below, not your memory of the law.

<rules>
{law}
</rules>

<taxpayer>
{taxpayer}
</taxpayer>

All amounts are whole rupees for the full financial year `fy`. gross_salary already includes hra_received.
Work out the tax under both regimes, rounding as the rules say. First list in `lines` every step that changes
the result, with the clause it comes from, then give the totals. If the rules do not fit this taxpayer or this year, say so in
`warning`; otherwise leave `warning` empty."""


def law_text(fy: str) -> str:
    return (LAW / f"fy{fy.replace('-', '_')}.md").read_text(encoding="utf-8")


def compute_llm(inp: TaxInput, repeat: int = 0, law: str | None = None, model: str | None = None) -> tuple[LlmAnswer | None, Reply]:
    """`law` replaces the year's rule text, to see what happens when it is out of date."""
    prompt = PROMPT.format(law=law or law_text(inp.fy), taxpayer=json.dumps(inp.model_dump(), indent=1))
    reply = ask("a_query_time", prompt, LlmAnswer, repeat, model)
    return reply.parse(LlmAnswer), reply
