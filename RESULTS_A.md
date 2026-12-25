# Project A: income-tax advisor

Salary income, resident individuals, FY 2024-25 (AY 2025-26) and then FY 2025-26 (AY 2026-27).

## 1. Three implementations compared

|  | (a) Hand-written rules | (b) LLM at query time | (c) LLM-compiled, as written | (c) LLM-compiled, reviewed |
| --- | --- | --- | --- | --- |
| Rupee-exact, both regimes, FY 2024-25 | 232 of 232 | **not run** | **not run** | **not run** |
| Rupee-exact, both regimes, FY 2025-26 | 232 of 232 | **not run** | **not run** | **not run** |
| Same answer in 10 runs | yes | **not run** | **not run** | **not run** |
| Typical latency | 0.14 ms | **not run** | **not run** | **not run** |
| Cost per 1,000 requests | $0.0000034 | **not run** | **not run** | **not run** |
| Every rupee traced to the right clause | 232 of 232 | **not run** | **not run** | **not run** |

**Answer key.** All 232 cases, not only the 30 asked for, were run through the Income Tax Department's own calculator, for both regimes and both years. They cover 21 categories, with cases just below, on and just above every threshold. That calculator takes salary *after* the HRA exemption, so I checked the HRA formula separately on the department's HRA calculator (all 54 combinations in the test set agree).

**Sample for the LLM.** (b) ran on 21 cases, one from each category, to stay inside the free tier. Its lines count as traced only if every rupee sits under the same clause as in the reviewed working.

**Is the model simply too small?** A stronger one, **not run**, got **not run** on the same 21 cases, at **not run** per 1,000 requests and **not run** each.

**What the check cannot show.** In 60 of the 232 cases the figure was capped before it was entered, because the calculator drops a claim that is over the limit instead of capping it. For 80D it tests only the ₹1,00,000 total, so the split of ₹25,000 or ₹50,000 by age rests on section 80D(2), not on the calculator.

## 2. Reading plain language

| 50 descriptions | Rules only | LLM labels, rules decide |
| --- | --- | --- |
| Complete: every field right | 24 of 33 | **not run** |
| Incomplete or contradictory: asked about the right thing | 8 of 17 | **not run** |
| **Wrong figures and no question asked** | **12** | **not run** |
| &nbsp;&nbsp;english | 11 of 15 | **not run** |
| &nbsp;&nbsp;form like | 1 of 1 | **not run** |
| &nbsp;&nbsp;casual | 3 of 4 | **not run** |
| &nbsp;&nbsp;hinglish | 9 of 12 | **not run** |
| &nbsp;&nbsp;incomplete | 7 of 10 | **not run** |
| &nbsp;&nbsp;contradictory | 1 of 7 | **not run** |
| &nbsp;&nbsp;self correction | 0 of 1 | **not run** |
| Cost per 1,000 messages | $0 | **not run** |
| Typical latency | under 1 ms | **not run** |

The third row matters most. A parser that asks one question too many is a nuisance. One that silently guesses gives a stranger the wrong tax.

In the hybrid the model only labels: "18.5 lakh" is the gross salary, per year. Code then rejects any amount whose quote is not in the message or reads as a different number, multiplies months by 12, adds up 80C items, and decides what to ask. It asks only when the answer can change the tax: a ₹22,000 premium for parents needs no question about their age, while ₹40,000 does. It also says what it took for granted.

## 3. Task 5: applying the FY 2025-26 changes

**What changed:** new slabs up to 30% above ₹24 lakh, a rebate of up to ₹60,000 for income up to ₹12 lakh, and marginal relief above that. The old regime did not change.

| | (a) Hand-written | (b) LLM at query time | (c) LLM-compiled |
|---|---|---|---|
| What I edited | 16 lines of one YAML file, no code | 9 lines of rule text | nothing by hand: the module was generated again from the text of (b) |
| Lines that changed | 16 | 9 | **not run** |
| Time, with an AI assistant | under 5 minutes, plus 4 to collect the official answers and 14 to read the Acts and correct the citations | under 3 minutes, plus the same reading | one call, then a full review |
| Re-checking all 232 cases | 0.04 s | a new set of paid calls | 0.04 s |

To see what breaks, I then left out one part of the change at a time.

| What was done | (a) wrong answers | Largest error | Errors raised | (b) LLM reading the same text |
| --- | --- | --- | --- | --- |
| Complete change | 0 of 232 | – | 0 | **not run** |
| Nothing updated | 191 of 232 | ₹1,43,000 | 0 | **not run** |
| Budget exactly as enacted in March 2025 (standard deduction not carried over) | 155 of 232 | ₹26,000 | 0 | **not run** |
| Rebate updated, slabs forgotten | 149 of 232 | ₹1,43,000 | 0 | **not run** |
| New 25% slab missed | 90 of 232 | ₹26,000 | 0 | **not run** |
| Slabs updated, rebate forgotten | 46 of 232 | ₹62,400 | 0 | **not run** |
| Rebate amount updated, 12 lakh limit forgotten | 46 of 232 | ₹62,400 | 0 | **not run** |
| 12 lakh limit updated, 60,000 amount forgotten | 19 of 232 | ₹36,400 | 0 | **not run** |
| Marginal relief left out (as on the department's help page) | 8 of 232 | ₹62,311 | 0 | **not run** |

| (c) LLM-compiled rules | Wrong answers | Errors raised |
| --- | --- | --- |
| Last year's module still in use | **not run** | **not run** |
| Recompiled, before review | **not run** | **not run** |
| Recompiled, after review | **not run** | **not run** |

**Every failure in the hand-written version was silent.** No partial update raised an error. Each one returned a normal-looking, wrong tax. Only the official answer key noticed.

**The most useful finding was in the law, not in the code.** The Budget of March 2025 moved the new slabs into a new clause (iii) of section 115BAC(1A), but the ₹75,000 standard deduction in section 16(ia) still pointed at clause (ii) only. Read literally, the deduction for FY 2025-26 had fallen back to ₹50,000. Parliament repaired that on 21 August 2025, with effect from 1 April 2025 (Act 29 of 2025, section 3). An advisor that encoded the Budget faithfully and stopped there would be wrong in 155 of 232 cases.

**My own silent failure.** My first rules files had every number right and several citations wrong, such as last year's Finance Act. No test failed, because the tests compared rupees only. I found it by reading the Gazette copies, and added a test that ties each citation to its year.

## 4. Final design for 100,000 users

```
message ──► LLM labels amounts ──► code checks quotes, does sums ──► question, or a complete form
                                                                              │
     answer with clauses ◄── reason and break-even ◄── both regimes ◄── year's rules file
```

| Component | Type | Why |
|---|---|---|
| Read the message | **Hybrid** | LLM labels with code checks: **not run** complete, **not run** silently wrong. Rules alone: 24 of 33 and 12. |
| Decide what to ask | **Rule** | **not run** right. Every reason to ask is a line of code that can be tested. |
| Calculate the tax | **Rule** | 232 of 232 in both years, 0.1 ms, every rupee traced. The LLM got **not run**, off by up to **not run**. |
| Explain the choice | **Rule** | Built from the same lines as the tax, so the words cannot disagree with the figures. |
| Write next year's rules | **Hybrid** | A person writes the YAML and an LLM independently compiles the same law. They must agree on 20,000 random people (now: **not run** disagreements). |
| Release a new year | **Rule and person** | Blocked until all official answers match and a reviewer signs. |

**Cost and load.** Tax arithmetic is free in practice: one core handles thousands of requests a second. The only running cost is reading messages, **not run** per 1,000. At three messages each, 100,000 users cost about **not run** a season. Asking an LLM for the tax as well would add **not run** per 1,000 requests, **not run** of waiting, and wrong answers.

**When something fails.** If the LLM is down, the form still works, because the tax never needs it. If its answer is unreadable or misquotes a number, the user gets a question. If a year has no rules file, the engine refuses rather than using last year's.

**Privacy.** Salaries and health premiums are personal. Gemini's free tier uses content to improve Google's products, so production needs the paid tier, which does not. Only the message is sent, never the name or PAN from the account.

### Staying correct through the next Budget

1. **The year is part of every request.** There is no "current rules" that a Budget could quietly make wrong.
2. **Budget day:** copy the YAML, change the numbers and their clauses, and mark the year *provisional*. The site says so.
3. **The enacted Act, and every later amendment:** read again. August 2025 shows why the Budget alone is not enough. A person watches the Gazette, because no test can notice a law nobody has read.
4. **Release gate:** all official answers for the new year match, the hand-written and compiled versions agree on 20,000 random people, and every citation belongs to the year.
5. **After release:** the 232 cases run against the official calculator every night, so we learn of a change before a user does.
6. **The Income-tax Act, 2025** replaces the 1961 Act from 1 April 2026 and renumbers the sections. Clause labels live in the YAML, so that is a data change too.

Points 1 and 4 exist in this repository, including the tests. The others are process, not code.

**What would change my mind.** If a model matched the official calculator on all 232 cases, in ten runs out of ten, I would still keep the rules: they cost nothing, answer in under a millisecond and can be read by an auditor. I would drop the LLM from the parser if most users turned out to prefer the form.
