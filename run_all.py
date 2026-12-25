"""One command that reproduces every reported number and rewrites the reports.

    python run_all.py            uses the saved Gemini answers, so no API key is needed
    python run_all.py --quick    tests, Project A and the reports only (about a minute)

Any answer that is not saved yet is requested live, which needs GEMINI_API_KEY in .env. A step that
cannot get its answers is reported as failed here and as "not run" in the reports.
"""
from __future__ import annotations

import subprocess
import sys
import time

A = [("Tests", ["-m", "pytest", "-q"]),
     ("A: compile the rules, FY 2024-25", ["-m", "project_a.llm.compile_rules", "2024-25"]),
     ("A: compile the rules, FY 2025-26", ["-m", "project_a.llm.compile_rules", "2025-26"]),
     ("A: accuracy, repeatability, cost", ["-m", "project_a.measure"]),
     ("A: the law change", ["-m", "project_a.law_change"])]
B = [("B: the data sample", ["project_b/fetch.py"]),
     ("B: real problems in the full year", ["-m", "project_b.profile_full"]),
     ("B: rules and statistics", ["-m", "project_b.evaluate"]),
     ("B: fault styles never seen before", ["-m", "project_b.unseen"]),
     ("B: LLM review", ["-m", "project_b.evaluate_llm"]),
     ("B: the pipeline, with and without the LLM", ["-m", "project_b.evaluate_pipeline"]),
     ("B: mapping a new customer's columns", ["-m", "project_b.onboarding"])]
REPORTS = [("Reports", ["-m", "common.report"])]


def main() -> int:
    if sys.version_info < (3, 12):
        sys.exit("Python 3.12 or newer is needed.")
    failed = []
    for name, args in A + ([] if "--quick" in sys.argv else B) + REPORTS:
        print(f"\n=== {name}", flush=True)
        start = time.time()
        if subprocess.run([sys.executable, *args]).returncode:
            failed.append(name)
        print(f"--- {time.time() - start:.0f}s", flush=True)
    print("\nAll steps finished." if not failed else f"\nFAILED: {', '.join(failed)}")
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
