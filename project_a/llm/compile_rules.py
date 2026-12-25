"""Implementation (c): the LLM turns the law into Python once; the Python then runs alone.

  python -m project_a.llm.compile_rules 2024-25

compiled/raw/ keeps exactly what the model wrote. compiled/ is the corrected version, and the only
one that may ship, once a person has signed REVIEW.md. Before either is saved the code must parse, may import only `decimal`,
and may not touch files, the network or Python internals.
"""
from __future__ import annotations

import ast
import importlib
import re
import sys
from pathlib import Path

from common.llm import STRONGER, ask
from project_a.llm.query_time import law_text
from project_a.schema import TaxInput

OUT = Path(__file__).parent / "compiled"
FIELDS = [f for f in TaxInput.model_fields if f != "fy"]
FORBIDDEN = {"open", "exec", "eval", "compile", "__import__", "globals", "locals", "getattr", "setattr", "input"}

PROMPT = """Turn the tax rules below into one Python module. Use only these rules, not your memory of the law.

<rules>
{law}
</rules>

Write exactly one public function:

    def compute(t: dict) -> dict

`t` has these keys, all whole rupees per year unless noted: {fields}.
`metro` and `parents_senior` are booleans and `age` is in years. gross_salary includes hra_received.

Return {{"old": R, "new": R}}, where R is a dict with the integer keys taxable_income, slab_tax,
rebate, surcharge, cess and total_tax, and "lines": a list of (label, amount, clause) tuples, one for
every step that changes the result.

Requirements:
- Use decimal.Decimal for all arithmetic and import nothing else.
- Keep exact values until the end, then drop paise from each reported figure. total_tax is
  slab_tax - rebate + surcharge + cess, added up from those whole-rupee figures.
- Put every rate, limit and cap in named constants at the top, each with its clause in a comment.

Reply with the Python code only."""


def check_safe(code: str) -> None:
    for node in ast.walk(ast.parse(code)):
        if isinstance(node, ast.Import) and any(a.name != "decimal" for a in node.names):
            raise ValueError("generated code imports something other than decimal")
        if isinstance(node, ast.ImportFrom) and node.module not in ("decimal", "__future__"):
            raise ValueError(f"generated code imports {node.module}")
        if isinstance(node, ast.Name) and node.id in FORBIDDEN:
            raise ValueError(f"generated code uses {node.id}")
        if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            raise ValueError(f"generated code touches {node.attr}")


def module_name(fy: str) -> str:
    return f"fy{fy.replace('-', '_')}"


def generate(fy: str) -> Path:
    """Ask once, check, and save. A corrected file is never overwritten. It is one call a year, so the
    stronger model is worth its price here."""
    reply = ask("a_compile", PROMPT.format(law=law_text(fy), fields=", ".join(FIELDS)), model=STRONGER)
    match = re.search(r"```(?:python)?\s*\n(.*?)```", reply.text, re.S)
    code = (match.group(1) if match else reply.text).strip() + "\n"
    check_safe(code)
    (OUT / "raw").mkdir(parents=True, exist_ok=True)
    (OUT / "raw" / "__init__.py").touch()
    name = module_name(fy) + ".py"
    (OUT / "raw" / name).write_text(f'"""Exactly as written by {reply.model} from llm/law/{module_name(fy)}.md. Not reviewed."""\n'
                                    + code, encoding="utf-8")
    if not (OUT / name).exists():
        (OUT / name).write_text(f'"""Written by {reply.model} from llm/law/{module_name(fy)}.md, then corrected: see REVIEW.md."""\n'
                                + code, encoding="utf-8")
    return OUT / name


def compute_compiled(inp: TaxInput, raw: bool = False) -> dict:
    module = importlib.import_module(f"project_a.llm.compiled.{'raw.' if raw else ''}{module_name(inp.fy)}")
    return module.compute(inp.model_dump(exclude={"fy"}))


if __name__ == "__main__":
    print("saved", generate(sys.argv[1]).name)
