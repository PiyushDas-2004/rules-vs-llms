# Project B: data-quality checks on NYC 311, 2023

3,224,723 requests. I counted real problems on the full year, on the city's own server. Detectors run on a one-in-ten sample (every key ending in 7): they learn from January to June and are tested on July to December.

## 1. Real problems in the raw data

| Problem | Rows | Example |
| --- | --- | --- |
| Garbled characters in the resolution text | 136,147 | `Â` where a space was meant |
| Closed exactly at midnight | 110,644 | a date without a time, stored as 00:00:00 |
| Same second, address, type and descriptor under different keys | 83,952 | 40,015 groups |
| Closed in the same second it was created | 62,611 | a duration of zero |
| No coordinates | 48,579 | cannot be put on a map |
| No descriptor | 39,318 | about 83% of Homeless Services requests |
| No ZIP code | 38,520 | 39% of police requests on 15 September, against 0.5% usually |
| Closed, with no resolution text | 20,475 | 44–46% of housing requests from 29 September to 5 October |
| Closed, with no closing date | 20,251 | Homeless Services: none until May, 67% from July on |
| Has a closing date but is not closed | 6,876 |  |
| Borough unspecified | 5,994 |  |
| Closed before it was created | 4,313 | 3,837 of them from the Department of Transportation, often by exactly 1–6 days |
| Closed, but the text says the conditions are still open | 3,629 | Housing: "The following complaint conditions are still open" |
| Complaint types that differ only in letter case | 18,689 | `HEAT/HOT WATER` and `Heat/Hot Water` (13 such pairs) |

**Three of these were found by my detectors, not by looking.** The blank-rate check kept alerting on batches I had called clean. Each time the city's full data confirmed it: the ZIP outage of 15 September, the week in which housing, building and water requests lost their resolution text, and the closing dates that Homeless Services stopped sending in late June.

## 2. Detectors compared

Each detector saw batches of 2,000 rows with one problem injected into 2% of rows. The LLM got fewer and shorter batches, to stay inside the free tier, so its intervals are wider.

| Problem | Detector | Batches caught | Rows found / flags right | Clean batches alerting (95% interval) | Cost per million rows | Rows per second | Clarity, 0–3 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Column renamed or dropped | Rules | 100% | – | 0% (0%–5%) | $0.000054 | 260,000 | 2.5 |
|  | Statistics | 100% | – | 0% (0%–5%) | $0.00000045 | 31 million | 2.1 |
|  | LLM | 75% | – | 100% (61%–100%) | $0.40 | 1,800 | 3.0 |
| Type change | Rules | 100% | – | 0% (0%–5%) | $0.00028 | 50,000 | 3.0 |
|  | Statistics | 28% | – | 0% (0%–5%) | $0.0026 | 5,400 | 3.0 |
|  | LLM | 75% | – | 100% (61%–100%) | $0.41 | 2,000 | 1.0 |
| Date format switches mid-batch | Rules | 100% | 100% / 100% | 0% (0%–5%) | $0.000039 | 360,000 | 3.0 |
|  | Statistics | 100% | 100% / 100% | 0% (0%–5%) | $0.000088 | 160,000 | 2.0 |
|  | LLM | 75% | 76% / 100% | 75% (41%–93%) | $46.63 | 40 | 2.7 |
| Latitude and longitude swapped | Rules | 100% | 100% / 100% | 0% (0%–5%) | $0.000014 | 990,000 | 3.0 |
|  | Statistics | 100% | 100% / 100% | 0% (0%–5%) | $0.0000085 | 1,600,000 | 3.0 |
|  | LLM | 100% | 88% / 100% | 75% (41%–93%) | $35.65 | 41 | 1.0 |
| Exact duplicates | Rules | 100% | 100% / 100% | 0% (0%–5%) | $0.0000015 | 9,200,000 | 3.0 |
|  | Statistics | 100% | 100% / 100% | 0% (0%–5%) | $0.0022 | 6,300 | 2.0 |
|  | LLM | 100% | 100% / 100% | 75% (41%–93%) | $37.58 | 41 | 2.0 |
| Near-duplicates | Rules | 100% | 100% / 73% | 100% (95%–100%) | $0.00026 | 53,000 | 1.8 |
|  | Statistics | 100% | 100% / 51% | 100% (95%–100%) | $0.0022 | 6,200 | 1.5 |
|  | LLM | 75% | 62% / 62% | 75% (41%–93%) | $37.86 | 39 | 0.3 |
| Blank spike in one agency | Rules | 90% | – | 6% (3%–14%) | $0.000083 | 170,000 | 3.0 |
|  | Statistics | 98% | – | 11% (6%–20%) | $0.00022 | 62,000 | 3.0 |
|  | LLM | 75% | – | 100% (61%–100%) | $0.41 | 2,000 | 2.7 |
| Closed before created | Rules | 100% | 100% / 100% | 0% (0%–5%) | $0.000052 | 270,000 | 3.0 |
|  | Statistics | 100% | 100% / 100% | 0% (0%–5%) | $0.000048 | 290,000 | 3.0 |
|  | LLM | 100% | 94% / 100% | 75% (41%–93%) | $37.14 | 39 | 1.5 |
| ZIP vs borough | Rules | 100% | 100% / 100% | 1% (0%–7%) | $0.00013 | 100,000 | 3.0 |
|  | Statistics | 100% | 73% / 100% | 4% (1%–10%) | $0.000014 | 980,000 | 3.0 |
|  | LLM | 100% | 44% / 100% | 75% (41%–93%) | $35.32 | 41 | 2.2 |
| Complaint type vs descriptor | Rules | 100% | 100% / 81% | 99% (93%–100%) | $0.00015 | 95,000 | 2.0 |
|  | Statistics | 100% | 95% / 100% | 5% (2%–12%) | $0.000096 | 140,000 | 3.0 |
|  | LLM | 100% | 74% / 61% | 100% (44%–100%) | $0.0034 | 140,000 | 2.0 |
| Resolution text vs status | Rules | 100% | 65% / 100% | 5% (2%–12%) | $0.000062 | 220,000 | 3.0 |
|  | Statistics | 100% | 57% / 26% | 100% (95%–100%) | $0.00016 | 85,000 | 3.0 |
|  | LLM | 100% | 53% / 49% | 100% (44%–100%) | $0.0033 | 190,000 | 2.0 |
| Personal data in free text | Rules | 100% | 66% / 99% | 29% (20%–39%) | $0.00011 | 130,000 | 3.0 |
|  | Statistics | 100% | 82% / 98% | 35% (25%–46%) | $0.000057 | 240,000 | 2.0 |
|  | LLM | 100% | 100% / 100% | 0% (0%–56%) | $0.0041 | 140,000 | 0.0 |

- **Caught** means the alert pointed at the damage: at least a quarter of the damaged rows, or the right column by name.
- **Clarity** gives one point each for naming the column, showing a real example, and saying what is normal. It is scored by code with my own word list, so judge the wording yourself: `results/b_detectors.json` keeps an example of every alert.
- **Clean** batches had rows with known real faults removed, partly with rules like the ones under test, so 0% is partly by construction. On the untouched data almost every batch alerts, mostly for good reason (section 4).
- **Also tried:** an isolation forest for *closed before created*. It found 1% of the damaged rows and alerted on most clean batches. Odd rows are mostly not wrong rows.

## 3. The test that changed my design

I wrote both the faults and the detectors, so near-perfect scores prove little. I therefore froze the detectors, wrote 37 new fault styles they had never met, and ran them once.

| Average share of damaged batches caught, over the 12 types | Faults I designed | 37 unseen styles |
| --- | --- | --- |
| Rules, version 1 (frozen before the styles were written) | – | 33% |
| Statistics, version 1 (frozen) | – | 52% |
| LLM | 90% | 78% |
| Rules, version 2 (improved after seeing the misses) | 99% | 73% |
| Statistics, version 2 | 94% | 58% |
| **Pipeline without the LLM** | 100% | 74% |
| **Pipeline with the LLM** | 100% | 91% |

**The LLM travelled best, and still cannot run alone.** It caught 78% of the unseen styles, against 33% and 52% for the frozen rules and statistics. But in every check except personal data it also alerted on at least three of four clean batches, and reading rows costs $35 to $47 per million. So the pipeline asks it only about distinct values, where it is cheap, and only about meaning.

**Rules fell furthest**, because each one asked a narrow question. "Are the coordinates swapped?" misses a lost minus sign; "are they inside the city?" does not. Version 2 replaces the narrow questions with general ones. Its score is no longer an unseen score, so I report both. The frozen version is still in the repository, and a test fails if anyone edits it.

The LLM's prompts were also written before the styles. Afterwards I added example values to its batch summary and asked for a reason with each verdict, so its results on damaged columns are slightly flattered.

<details><summary>All 37 styles</summary>

| Type | Unseen style | Rules v1 | Statistics v1 | LLM | Pipeline, no LLM | Pipeline |
| --- | --- | --- | --- | --- | --- | --- |
| Column renamed or dropped | header has a trailing space | 100% | 100% | 100% | 100% | 100% |
| Column renamed or dropped | column is there but empty | 0% | 0% | 100% | 100% | 100% |
| Column renamed or dropped | two columns changed places | 0% | 0% | 100% | 100% | 100% |
| Type change | decimal comma | 100% | 100% | 100% | 100% | 100% |
| Type change | ids in scientific notation | 100% | 100% | 100% | 100% | 100% |
| Type change | words became codes | 0% | 0% | 100% | 100% | 100% |
| Date format switches mid-batch | epoch milliseconds | 100% | 100% | 100% | 100% | 100% |
| Date format switches mid-batch | day and month changed places | 0% | 0% | 0% | 100% | 100% |
| Date format switches mid-batch | clock moved five hours | 0% | 0% | 100% | 100% | 100% |
| Latitude and longitude swapped | longitude lost its minus | 0% | 100% | 100% | 100% | 100% |
| Latitude and longitude swapped | both coordinates zero | 0% | 100% | 0% | 100% | 100% |
| Latitude and longitude swapped | coordinates in feet | 0% | 100% | 0% | 100% | 100% |
| Exact duplicates | a block was sent twice | 100% | 100% | 100% | 100% | 100% |
| Exact duplicates | same key other letter case | 0% | 100% | 100% | 100% | 100% |
| Exact duplicates | rows from an earlier batch | 0% | 0% | 0% | 0% | 0% |
| Near-duplicates | house number typo | 0% | 100% | 0% | 100% | 100% |
| Near-duplicates | repeated 25 minutes later | 0% | 100% | 100% | 60% | 60% |
| Near-duplicates | compass and road shortened | 100% | 100% | 100% | 0% | 0% |
| Blank spike in one agency | blanks written as na | 0% | 0% | 0% | 100% | 100% |
| Blank spike in one agency | blanks in an unwatched column | 0% | 0% | 100% | 100% | 100% |
| Blank spike in one agency | small spike in every agency | 20% | 100% | 100% | 100% | 100% |
| Closed before created | closed in 1900 | 100% | 100% | 100% | 100% | 100% |
| Closed before created | created in the future | 0% | 0% | 100% | 100% | 100% |
| Closed before created | closed years later by a typo | 0% | 0% | 0% | 100% | 100% |
| ZIP vs borough | borough wrong and zip right | 100% | 0% | 100% | 100% | 100% |
| ZIP vs borough | zip from another state | 0% | 0% | 100% | 100% | 100% |
| ZIP vs borough | zip digits transposed | 0% | 0% | 100% | 100% | 100% |
| Complaint type vs descriptor | junk descriptor | 100% | 0% | 100% | 0% | 100% |
| Complaint type vs descriptor | complaint and descriptor changed places | 100% | 0% | 0% | 0% | 0% |
| Complaint type vs descriptor | descriptors slipped one row | 100% | 100% | 100% | 100% | 100% |
| Resolution text vs status | closed with unfinished work in new words | 0% | 0% | 100% | 0% | 100% |
| Resolution text vs status | open with finished work in new words | 0% | 100% | 100% | 0% | 100% |
| Personal data in free text | phone in other formats | 0% | 100% | 100% | 100% | 100% |
| Personal data in free text | email spelled out | 0% | 0% | 100% | 0% | 100% |
| Personal data in free text | name in an ordinary sentence | 0% | 100% | 100% | 0% | 100% |
| Personal data in free text | home address of a person | 0% | 100% | 100% | 0% | 100% |
| Personal data in free text | text that gives orders to the model | 100% | 100% | 100% | 100% | 100% |

</details>

**Still missed:** rows sent again from an earlier batch (this needs a memory of past keys), addresses respelled with abbreviations I do not normalise, and the same call repeated 25 minutes later, which often is a second real call.

## 4. The hybrid pipeline

**End to end it catches 100% of the damaged batches I designed and 91% of the unseen ones, for $0.020 per million rows.** Without the LLM the unseen figure is 74%. Of the clean batches, 23 of 80 alert with the LLM and 33 of 80 without it.

| Problem | 2% of rows damaged, no LLM | with LLM | 0.5% damaged, no LLM | with LLM |
| --- | --- | --- | --- | --- |
| Column renamed or dropped | 100% | 100% | – | – |
| Type change | 100% | 100% | – | – |
| Date format switches mid-batch | 100% (100% of rows) | 100% (100% of rows) | 100% (100% of rows) | 100% (100% of rows) |
| Latitude and longitude swapped | 100% (100% of rows) | 100% (100% of rows) | 100% (100% of rows) | 100% (100% of rows) |
| Exact duplicates | 100% (100% of rows) | 100% (100% of rows) | 100% (100% of rows) | 100% (100% of rows) |
| Near-duplicates | 100% (82% of rows) | 100% (82% of rows) | 100% (70% of rows) | 100% (70% of rows) |
| Blank spike in one agency | 100% | 100% | – | – |
| Closed before created | 100% (100% of rows) | 100% (100% of rows) | 100% (100% of rows) | 100% (100% of rows) |
| ZIP vs borough | 100% (100% of rows) | 100% (100% of rows) | 100% (100% of rows) | 100% (100% of rows) |
| Complaint type vs descriptor | 100% (95% of rows) | 100% (76% of rows) | 100% (90% of rows) | 100% (74% of rows) |
| Resolution text vs status | 100% (60% of rows) | 100% (58% of rows) | 100% (70% of rows) | 80% (46% of rows) |
| Personal data in free text | 100% (66% of rows) | 100% (99% of rows) | 100% (62% of rows) | 100% (96% of rows) |

| Batches with any alert | Without the LLM | With the LLM |
| --- | --- | --- |
| Known faults removed | 33 of 80: personal data in free text 23, blank spike in one agency 9, resolution text vs status 4, complaint type vs descriptor 4, near-duplicates 2, zip vs borough 1 | 23 of 80: blank spike in one agency 9, complaint type vs descriptor 8, resolution text vs status 4, near-duplicates 2, zip vs borough 1, personal data in free text 1 |
| City data as published | 85 of 85: blank spike in one agency 74, resolution text vs status 70, closed before created 34, personal data in free text 24, near-duplicates 5, complaint type vs descriptor 4, zip vs borough 1 | 80 of 85: blank spike in one agency 74, closed before created 34, complaint type vs descriptor 9, near-duplicates 5, resolution text vs status 4, zip vs borough 1, personal data in free text 1 |

"No LLM" is the same pipeline with the LLM switched off, so the difference is what the LLM is worth. It matters for free text and for junk in an unfamiliar category, and nowhere else. It has a price too: on the faults I designed, the local checks it replaces (complaint type against descriptor, and resolution text against status) find more of the damaged rows. The next version should run both.

**An LLM needs the customer's history.** At first it alerted on every clean batch. By meaning it was right: the city closes requests whose text says "will be repaired within 30 days". But the city always does that. The LLM called 26 of the 546 texts from the reference weeks contradictions. Wording that was already usual there now raises nothing. I added this after seeing the result, so the clean-batch figure is slightly flattered.

**How the LLM is used matters more than which one.** A year of the whole city holds 3,224,723 rows but only 919 different pairs of status and text, and 1,224 pairs of complaint and descriptor. The pipeline therefore asks about each *value* once and remembers the verdict. That costs $0.062 for the year. Reading every row instead would cost $1,766 for a single day at the scale below.

## 5. Scale: 50 million rows a day, 120 customers, different schemas

```
customer file ─► column map ─► rules on every row ─► alerts at once
                 (made once)   levels per batch  ─► alerts at once
                               new values ─► mask contacts ─► queue ─► LLM ─► verdict store ─► alerts in minutes
```

**Different schemas.** Checks are written against roles (key, opened, closed, region, category, text), not against column names. A new customer needs one thing: a map from their columns to those roles. I tried three ways, on made-up customers with their own names and formats:

| Columns mapped correctly | abbreviated | spanish | coded |
| --- | --- | --- | --- |
| Similar names | 6 of 15 | 5 of 15 | 2 of 15 |
| Similar content | 6 of 15 | 6 of 15 | 6 of 15 |
| One LLM call | 15 of 15 | 15 of 15 | 13 of 15 |

So an LLM drafts the map once per customer, a person confirms it, and from then on it is configuration. The first two clean weeks then set that customer's own baselines.

**Load.** The local checks run at 13,000 rows a second on one laptop core, so 50 million rows take about 1.1 core-hours a day, or $0.055. Batches are independent, so more cores finish sooner. Every row rule can also be written in SQL and run inside the customer's warehouse.

**LLM cost.** It follows new values, not rows. In the city's data 972 new values arrive per million rows once the first months are known. For 120 customers like this one, day one costs about $2.30 and a normal day about $1.40. The risk is a customer whose every text is unique. There I set a daily budget per customer and judge a sample, and rules still cover every row.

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
