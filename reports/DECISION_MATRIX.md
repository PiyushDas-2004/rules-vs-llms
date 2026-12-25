# Decision matrix

One row per component or check. "LLM" appears only where a measurement shows it beats the alternatives.

## Project A

| Component | Decision | Measurement behind it | What would change it |
|---|---|---|---|
| Tax arithmetic | **Rule** | 232 of 232 official answers in both years, {{a_ms}}, all traced. LLM: {{a_llm_exact}} (FY 2024-25) and {{a_llm_exact_new}} (FY 2025-26). | Nothing foreseeable: rules are exact, free and auditable. |
| Which regime, and why | **Rule** | Derived from the same lines as the tax, so it cannot contradict it. | – |
| Reading the message | **Hybrid** | LLM labels, code checks: {{a_parser_complete}} complete and {{a_parser_silent}} silently wrong. Rules only: {{a_regex_complete}} and {{a_regex_silent}}. | If most users choose the form. |
| When to ask a question | **Rule** | {{a_parser_ask}} right with LLM labels. Each reason to ask is one tested line. | – |
| Amounts in Indian notation | **Rule** | The code re-reads every quoted amount ("18.5 lakh", "pachaas hazaar") and rejects a mismatch. | – |
| Next year's rules | **Hybrid** | Hand-written YAML checked against an LLM-compiled version on 20,000 random people: {{a_disagreements}} disagreements. | If two people wrote the rules independently. |
| Noticing that the law changed | **Person** | No partial update raised an error; the literal March 2025 Budget is wrong in {{a_march_wrong}} of 232 cases. | An official machine-readable feed of amendments. |

## Project B

Figures are *damaged batches caught / clean batches that alert*. RESULTS_B.md has rows, costs and intervals.

| Check | Decision | Rules | Statistics | LLM | Why |
|---|---|---|---|---|---|
| Column renamed or dropped | **Rule** | {{m_column_missing}} | A list of expected columns is exact and free. Version 2 also notices a column that is present but empty. |
| Type change | **Rule** | {{m_type_change}} | Same reason. Version 2 also notices familiar words replaced by codes. |
| Date format | **Rule** | {{m_date_format_switch}} | One pattern, plus "within a week of the rest of the batch" for swapped day and month. |
| Coordinates | **Rule** | {{m_swapped_coordinates}} | "Inside the city?" covers swapped, zero, sign and unit errors with one check. |
| Exact duplicates | **Rule** | {{m_exact_duplicate}} | The key must be unique. Comparing text finds the same rows far more slowly. |
| Near-duplicates | **Rule + level** | {{m_near_duplicate}} | Some repeats are real, so single pairs always alert. The pipeline alerts when their share is above normal. |
| Blank spike | **Statistics** | {{m_null_spike}} | Every agency has its own normal. A fixed limit is wrong for most of them. |
| Closed before created | **Rule** | {{m_closed_before_created}} | A comparison of two dates. An isolation forest found 1% of the bad rows. |
| ZIP vs borough | **Rule** | {{m_zip_borough_mismatch}} | A lookup learned from the data itself. Coordinates miss wrong ZIPs that are close by. |
| Complaint vs descriptor | **Rule, then LLM** | {{m_complaint_descriptor_mismatch}} | The rule finds pairs it has never seen; most are fine. The LLM judges each new pair once. |
| Resolution vs status | **LLM** | {{m_resolution_contradicts_status}} | Meaning, not keywords. Rules caught none of the new wordings. |
| Personal data | **Rule, then LLM** | {{m_personal_data}} | Rules find and mask contact details. The LLM reads the rest for names and addresses. |
| Mapping a new customer's columns | **LLM, then person** | – | 6 of 15 columns | {{m_onboarding}} | Column names carry meaning. Done once per customer, so the cost is irrelevant. |
