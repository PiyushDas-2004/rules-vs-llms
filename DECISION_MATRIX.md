# Decision matrix

One row per component or check. "LLM" appears only where a measurement shows it beats the alternatives.

## Project A

| Component | Decision | Measurement behind it | What would change it |
|---|---|---|---|
| Tax arithmetic | **Rule** | 232 of 232 official answers in both years, 0.1 ms, all traced. LLM: **not run** (FY 2024-25) and **not run** (FY 2025-26). | Nothing foreseeable: rules are exact, free and auditable. |
| Which regime, and why | **Rule** | Derived from the same lines as the tax, so it cannot contradict it. | – |
| Reading the message | **Hybrid** | LLM labels, code checks: **not run** complete and **not run** silently wrong. Rules only: 24 of 33 and 12. | If most users choose the form. |
| When to ask a question | **Rule** | **not run** right with LLM labels. Each reason to ask is one tested line. | – |
| Amounts in Indian notation | **Rule** | The code re-reads every quoted amount ("18.5 lakh", "pachaas hazaar") and rejects a mismatch. | – |
| Next year's rules | **Hybrid** | Hand-written YAML checked against an LLM-compiled version on 20,000 random people: **not run** disagreements. | If two people wrote the rules independently. |
| Noticing that the law changed | **Person** | No partial update raised an error; the literal March 2025 Budget is wrong in 155 of 232 cases. | An official machine-readable feed of amendments. |

## Project B

Figures are *damaged batches caught / clean batches that alert*. RESULTS_B.md has rows, costs and intervals.

| Check | Decision | Rules | Statistics | LLM | Why |
|---|---|---|---|---|---|
| Column renamed or dropped | **Rule** | 100% / 0% | 100% / 0% | **not run** | A list of expected columns is exact and free. Version 2 also notices a column that is present but empty. |
| Type change | **Rule** | 100% / 0% | 28% / 0% | **not run** | Same reason. Version 2 also notices familiar words replaced by codes. |
| Date format | **Rule** | 100% / 0% | 100% / 0% | **not run** | One pattern, plus "within a week of the rest of the batch" for swapped day and month. |
| Coordinates | **Rule** | 100% / 0% | 100% / 0% | **not run** | "Inside the city?" covers swapped, zero, sign and unit errors with one check. |
| Exact duplicates | **Rule** | 100% / 0% | 100% / 0% | **not run** | The key must be unique. Comparing text finds the same rows far more slowly. |
| Near-duplicates | **Rule + level** | 100% / 100% | 100% / 100% | **not run** | Some repeats are real, so single pairs always alert. The pipeline alerts when their share is above normal. |
| Blank spike | **Statistics** | 90% / 6% | 98% / 11% | **not run** | Every agency has its own normal. A fixed limit is wrong for most of them. |
| Closed before created | **Rule** | 100% / 0% | 100% / 0% | **not run** | A comparison of two dates. An isolation forest found 1% of the bad rows. |
| ZIP vs borough | **Rule** | 100% / 1% | 100% / 4% | **not run** | A lookup learned from the data itself. Coordinates miss wrong ZIPs that are close by. |
| Complaint vs descriptor | **Rule, then LLM** | 100% / 99% | 100% / 5% | **not run** | The rule finds pairs it has never seen; most are fine. The LLM judges each new pair once. |
| Resolution vs status | **LLM** | 100% / 5% | 100% / 100% | **not run** | Meaning, not keywords. Rules caught none of the new wordings. |
| Personal data | **Rule, then LLM** | 100% / 29% | 100% / 35% | **not run** | Rules find and mask contact details. The LLM reads the rest for names and addresses. |
| Mapping a new customer's columns | **LLM, then person** | – | 6 of 15 columns | **not run** | Column names carry meaning. Done once per customer, so the cost is irrelevant. |
