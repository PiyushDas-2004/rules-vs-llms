# Project B: data-quality checks on NYC 311, 2023

{{b_rows}} requests. I counted real problems on the full year, on the city's own server. Detectors run on a one-in-ten sample (every key ending in 7): they learn from January to June and are tested on July to December.

## 1. Real problems in the raw data

{{b_real_problems}}

**Three of these were found by my detectors, not by looking.** The blank-rate check kept alerting on batches I had called clean. Each time the city's full data confirmed it: the ZIP outage of 15 September, the week in which housing, building and water requests lost their resolution text, and the closing dates that Homeless Services stopped sending in late June.

## 2. Detectors compared

Each detector saw batches of 2,000 rows with one problem injected into 2% of rows. The LLM got fewer and shorter batches, to stay inside the free tier, so its intervals are wider.

{{b_detectors}}

- **Caught** means the alert pointed at the damage: at least a quarter of the damaged rows, or the right column by name.
- **Clarity** gives one point each for naming the column, showing a real example, and saying what is normal. It is scored by code with my own word list, so judge the wording yourself: `results/b_detectors.json` keeps an example of every alert.
- **Clean** batches had rows with known real faults removed, partly with rules like the ones under test, so 0% is partly by construction. On the untouched data almost every batch alerts, mostly for good reason (section 4).
- **Also tried:** an isolation forest for *closed before created*. It found 1% of the damaged rows and alerted on most clean batches. Odd rows are mostly not wrong rows.

## 3. The test that changed my design

I wrote both the faults and the detectors, so near-perfect scores prove little. I therefore froze the detectors, wrote 37 new fault styles they had never met, and ran them once.

{{b_unseen}}

**The LLM travelled best, and still cannot run alone.** It caught {{b_unseen_llm}} of the unseen styles, against {{b_unseen_rules_v1}} and {{b_unseen_stats_v1}} for the frozen rules and statistics. But in every check except personal data it also alerted on at least three of four clean batches, and reading rows costs $35 to $47 per million. So the pipeline asks it only about distinct values, where it is cheap, and only about meaning.

**Rules fell furthest**, because each one asked a narrow question. "Are the coordinates swapped?" misses a lost minus sign; "are they inside the city?" does not. Version 2 replaces the narrow questions with general ones. Its score is no longer an unseen score, so I report both. The frozen version is still in the repository, and a test fails if anyone edits it.

The LLM's prompts were also written before the styles. Afterwards I added example values to its batch summary and asked for a reason with each verdict, so its results on damaged columns are slightly flattered.

<details><summary>All 37 styles</summary>

{{b_unseen_styles}}

</details>

**Still missed:** rows sent again from an earlier batch (this needs a memory of past keys), addresses respelled with abbreviations I do not normalise, and the same call repeated 25 minutes later, which often is a second real call.

## 4. The hybrid pipeline

**End to end it catches {{b_seen_with}} of the damaged batches I designed and {{b_unseen_with}} of the unseen ones, for {{b_cost_per_million}} per million rows.** Without the LLM the unseen figure is {{b_unseen_without}}. Of the clean batches, {{b_clean_with}} alert with the LLM and {{b_clean_without}} without it.

{{b_pipeline}}

{{b_quiet}}

"No LLM" is the same pipeline with the LLM switched off, so the difference is what the LLM is worth. It matters for free text and for junk in an unfamiliar category, and nowhere else. It has a price too: on the faults I designed, the local checks it replaces (complaint type against descriptor, and resolution text against status) find more of the damaged rows. The next version should run both.

**An LLM needs the customer's history.** At first it alerted on every clean batch. By meaning it was right: the city closes requests whose text says "will be repaired within 30 days". But the city always does that. The LLM called {{b_usual_called}} of the {{b_usual_texts}} texts from the reference weeks contradictions. Wording that was already usual there now raises nothing. I added this after seeing the result, so the clean-batch figure is slightly flattered.

**How the LLM is used matters more than which one.** A year of the whole city holds {{b_rows}} rows but only {{b_texts}} different pairs of status and text, and {{b_pairs}} pairs of complaint and descriptor. The pipeline therefore asks about each *value* once and remembers the verdict. That costs {{b_llm_year}} for the year. Reading every row instead would cost {{b_llm_every_row_day}} for a single day at the scale below.

## 5. Scale: 50 million rows a day, 120 customers, different schemas

```
customer file ─► column map ─► rules on every row ─► alerts at once
                 (made once)   levels per batch  ─► alerts at once
                               new values ─► mask contacts ─► queue ─► LLM ─► verdict store ─► alerts in minutes
```

**Different schemas.** Checks are written against roles (key, opened, closed, region, category, text), not against column names. A new customer needs one thing: a map from their columns to those roles. I tried three ways, on made-up customers with their own names and formats:

{{b_onboarding}}

So an LLM drafts the map once per customer, a person confirms it, and from then on it is configuration. The first two clean weeks then set that customer's own baselines.

**Load.** The local checks run at {{b_speed}} rows a second on one laptop core, so 50 million rows take about {{b_core_hours}} core-hours a day, or {{b_cpu_day}}. Batches are independent, so more cores finish sooner. Every row rule can also be written in SQL and run inside the customer's warehouse.

**LLM cost.** It follows new values, not rows. In the city's data {{b_new_per_million}} new values arrive per million rows once the first months are known. For 120 customers like this one, day one costs about {{b_llm_first_day}} and a normal day about {{b_llm_steady_day}}. The risk is a customer whose every text is unique. There I set a daily budget per customer and judge a sample, and rules still cover every row.

**What keeps alerts believable**

- One alert per customer, check and column a day, with an example and what is normal. The people who get 100 alerts read none.
- Near-duplicates alert on their *level*, not on each pair, because some repeats are real.
- A lasting change alerts until someone accepts it as the new normal. Homeless Services' missing dates would otherwise alert for six months, or be learned as normal by the next retraining, which is worse.

**Safety**

- Phone numbers and email addresses are masked before anything is sent. Verdicts and texts are never shared between customers.
- Texts come from outside and may try to give the model orders. The rule's alert about a contact detail stands unless the model names the organisation it belongs to *and* that name is in the text. A manipulated answer therefore cannot silence it.
- A batch with a damaged column never reaches the LLM. Every value in it would look new and flood the queue with one known fault.
- If the LLM is down, rules and statistics still alert at once. New values wait in the queue, and the number waiting is reported, so the gap is visible.

**Next steps:** a store of recent keys for rows that are sent twice, a full table of address abbreviations, and thresholds that learn from alerts people dismiss.
