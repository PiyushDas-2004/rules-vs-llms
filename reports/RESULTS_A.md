# Project A: income-tax advisor

Salary income, resident individuals, FY 2024-25 (AY 2025-26) and then FY 2025-26 (AY 2026-27).

## 1. Three implementations compared

{{a_comparison}}

**Answer key.** All 232 cases, not only the 30 asked for, were run through the Income Tax Department's own calculator, for both regimes and both years. They cover 21 categories, with cases just below, on and just above every threshold. That calculator takes salary *after* the HRA exemption, so I checked the HRA formula separately on the department's HRA calculator (all 54 combinations in the test set agree).

**Sample for the LLM.** (b) ran on 21 cases, one from each category, to stay inside the free tier. Its lines count as traced only if every rupee sits under the same clause as in the hand-written rules.

**Where the LLM goes wrong.** In {{a_llm_slab_wrong}} wrong answers the taxable income was still right, and the first wrong figure was the tax on the slabs. The model applies the law correctly and then fails at the addition, which is the part a computer does best.

**The same question ten times.** On three inputs the small model gave {{a_repeat_answers}} different answers in ten runs, and {{a_repeat_right}} were right. Google has deprecated the temperature setting for these models, so no switch makes them repeatable.

**Is the model simply too small?** Yes. The strongest model on the free tier, {{a_strong_model}}, got {{a_strong_exact}} of these cases right before its daily limit ended the test. But each answer took about {{a_strong_seconds}}, and 1,000 of them cost {{a_strong_cost}}. The rules are right as well, in {{a_ms}}, for almost nothing. So the question is not whether an LLM *can* calculate this tax, but why anyone should pay one to.

**What checking (c) against (a) found.** As written, both of Gemini's modules matched every official answer. On 20,000 random people, though, they differed from my rules {{a_raw_disagreements}} times, by at most {{a_raw_gap}}. The cause was my own rule text: the department's HRA calculator drops the paise of the exemption, and I had not said so. One line was corrected in each module, and now {{a_disagreements}} differ. The 232 official cases could not have shown this, because none of them has a fractional exemption.

**What the check cannot show.** In 60 of the 232 cases the figure was capped before it was entered, because the calculator drops a claim that is over the limit instead of capping it. For 80D it tests only the ₹1,00,000 total, so the split of ₹25,000 or ₹50,000 by age rests on section 80D(2), not on the calculator.

## 2. Reading plain language

{{a_parsers}}

The third row matters most. A parser that asks one question too many is a nuisance. One that silently guesses gives a stranger the wrong tax.

In the hybrid the model only labels: "18.5 lakh" is the gross salary, per year. Code then rejects any amount whose quote is not in the message or reads as a different number, multiplies months by 12, adds up 80C items, and decides what to ask. It asks only when the answer can change the tax: a ₹22,000 premium for parents needs no question about their age, while ₹40,000 does. It also says what it took for granted.

## 3. Task 5: applying the FY 2025-26 changes

**What changed:** new slabs up to 30% above ₹24 lakh, a rebate of up to ₹60,000 for income up to ₹12 lakh, and marginal relief above that. The old regime did not change.

| | (a) Hand-written | (b) LLM at query time | (c) LLM-compiled |
|---|---|---|---|
| What I edited | {{a_yaml_lines}} lines of one YAML file, no code | {{a_law_lines}} lines of rule text | nothing by hand: the module was generated again from the text of (b) |
| Lines that changed | {{a_yaml_lines}} | {{a_law_lines}} | {{a_module_lines}} |
| Time, with an AI assistant | under 5 minutes, plus 4 to collect the official answers and 14 to read the Acts and correct the citations | under 3 minutes, plus the same reading | one call, then a full review |
| Re-checking all 232 cases | {{a_recheck}} | a new set of paid calls | {{a_recheck}} |

To see what breaks, I then left out one part of the change at a time.

{{a_law_change}}

{{a_law_change_compiled}}

**Every failure was silent, in all three versions.** Each returned a normal-looking, wrong tax, and only the official answer key noticed.

- **(a)** No partial update raised an error.
- **(b)** The prompt names the tax year and asks for a warning if the rules do not fit it. Given last year's text, the small model warned in {{a_old_text_warned}} cases. It was wrong even with the correct text, so its answers cannot show whether the text is up to date.
- **(c)** Last year's module ran without complaint and was wrong in {{a_old_module_wrong}} cases. Recompiling fixed it, but the model rewrote the module: {{a_module_lines}} changed lines to review, against {{a_yaml_lines}} in the YAML. That is why the YAML is the source and the compiled copy is the check.

**The most useful finding was in the law, not in the code.** The Budget of March 2025 moved the new slabs into a new clause (iii) of section 115BAC(1A), but the ₹75,000 standard deduction in section 16(ia) still pointed at clause (ii) only. Read literally, the deduction for FY 2025-26 had fallen back to ₹50,000. Parliament repaired that on 21 August 2025, with effect from 1 April 2025 (Act 29 of 2025, section 3). An advisor that encoded the Budget faithfully and stopped there would be wrong in {{a_march_wrong}} of 232 cases.

**My own silent failure.** My first rules files had every number right and several citations wrong, such as last year's Finance Act. No test failed, because the tests compared rupees only. I found it by reading the Gazette copies, and added a test that ties each citation to its year.

## 4. Final design for 100,000 users

```
message ──► LLM labels amounts ──► code checks quotes, does sums ──► question, or a complete form
                                                                              │
     answer with clauses ◄── reason and break-even ◄── both regimes ◄── year's rules file
```

| Component | Type | Why |
|---|---|---|
| Read the message | **Hybrid** | LLM labels with code checks: {{a_parser_complete}} complete, {{a_parser_silent}} silently wrong. Rules alone: {{a_regex_complete}} and {{a_regex_silent}}. |
| Decide what to ask | **Rule** | {{a_parser_ask}} right. Every reason to ask is a line of code that can be tested. |
| Calculate the tax | **Rule** | 232 of 232 in both years, {{a_ms}}, every rupee traced. The LLM got {{a_llm_exact}}, off by up to {{a_llm_error}}. |
| Explain the choice | **Rule** | Built from the same lines as the tax, so the words cannot disagree with the figures. |
| Write next year's rules | **Hybrid** | A person writes the YAML and an LLM independently compiles the same law. They must agree on 20,000 random people (now: {{a_disagreements}} disagreements). |
| Release a new year | **Rule and person** | Blocked until all official answers match and a reviewer signs. |

**Cost and load.** Tax arithmetic is free in practice: one core handles thousands of requests a second. The only running cost is reading messages, {{a_parser_cost}} per 1,000. At three messages each, 100,000 users cost about {{a_season_cost}} a season. Asking the small LLM for the tax as well would add {{a_llm_cost}} per 1,000 requests, {{a_llm_seconds}} of waiting, and mostly wrong answers. The strong one would add {{a_strong_cost}} and about {{a_strong_seconds}}.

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
