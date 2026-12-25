# How AI was used

## Tools

| Tool | Used for |
|---|---|
| Claude Code (Claude Opus) | Planning, code, tests, reading the Gazette copies of the Acts, running the experiments, and drafting these documents. |
| Gemini, free tier | The models under test: {{a_small_model}} (Project A), {{a_strong_model}} (compiling the rules, and as the stronger comparison) and {{b_model}} (Project B). Every answer is saved in `results/llm_cache`. |

Claude wrote the code, the tests and the first draft of these documents.

**My part:** I gave Claude the assignment, asked for a full re-check of the finished work before any LLM call was made, and questioned whether the Gemini calls were needed at all when a local model was available. My own line-by-line review of the compiled rules is still open (`project_a/llm/compiled/REVIEW.md`).

## Where the AI was wrong, and how it was caught

**Right numbers, wrong law.** The first rules files cited the wrong provisions. FY 2024-25 rates were credited to the Finance (No. 2) Act 2024; that year's rates are in the First Schedule of the *Finance Act 2025*. The FY 2025-26 slabs were credited to clause (ii) of section 115BAC(1A) instead of the new clause (iii).

- **Why nothing failed:** every number was right, so all 232 comparisons with the official calculator passed. The tests checked rupees, not reasons.
- **How it was caught:** I asked for a full re-check of the finished work. In it, Claude read the enacted Acts in the Gazette of India and compared them with each citation.
- **What changed:** every citation was corrected, the Gazette links are in the rules files, and a test now ties each citation to its year.
- **What it led to:** the same reading turned up the August 2025 repair of the standard deduction, which became the main finding of Task 5.

## Other mistakes worth knowing about

- **A flattering benchmark.** Claude wrote both the injected faults and the detectors, and the scores were close to 100%. On 37 fault styles written after the detectors were frozen, the rules scored {{b_unseen_rules_v1}}. Both numbers are reported.
- **"Clean" data that was not clean.** Blank-rate alerts on clean batches looked like false alarms. Checking them against all 3.2 million rows showed that they were real outages.
- **An unfair test.** One unseen style swaps day and month, which is impossible after the 12th. Those undamaged batches were counted as misses until the odd 60% score gave it away.
- **A setting that no longer exists.** The code set the temperature to 0 so that Gemini would repeat its answers. Google has deprecated that setting and ignores it without a warning. Reading the current documentation before the runs showed it, and it was removed.

## Rules I kept

- No LLM result is ever filled in. A step without a real, saved answer prints **not run**.
- The model under test never sees the answer key.
- Only invented phone numbers (555-01xx) and `example.com` addresses are injected as personal data.
