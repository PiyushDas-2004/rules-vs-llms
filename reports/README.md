# Rules or LLMs? An income-tax advisor and a data-quality pipeline

Two projects, one question: where does an LLM earn its place?

| | Rules and statistics do | The LLM does |
|---|---|---|
| **A. Tax advisor** | all arithmetic, every decision to ask a question, the explanation | labels the numbers in a message; drafts a second, independent copy of next year's rules |
| **B. Data quality** | nine of the twelve checks, on every row | judges each *new* text and category pair, once |

- **Tax:** the rules match the Income Tax Department's calculator to the rupee in 232 of 232 cases, for both years. Gemini, given the same rules as text, got {{a_llm_exact}}.
- **Plain language:** rules alone give {{a_regex_silent}} of 50 people a wrong answer without asking. With an LLM labelling and code checking, {{a_parser_silent}}.
- **Data quality:** my rules caught almost every fault I had designed. On 37 fault styles written after they were frozen, they caught 34%. That test decided where the LLM belongs.
- **Cost:** 3.2 million rows hold only {{b_texts}} different status and text pairs, so the LLM reads values, not rows: {{b_llm_year}} for the whole year.

## Run it

Needs Python 3.12 or newer (tested on 3.12 and 3.13).

```
python -m venv .venv
.venv\Scripts\activate            # Mac or Linux: source .venv/bin/activate
pip install -r requirements.txt
python run_all.py
```

`run_all.py` runs the tests, reproduces every number and rewrites these documents. It needs no API key, because every Gemini answer is saved in `results/llm_cache`, and no download, because the 22 MB data sample is included. It takes about 20 minutes. `python run_all.py --quick` covers the tests and Project A in about a minute.

On Windows, use a short folder such as `C:\work`, because some packages have very long file paths.

To ask Gemini again, copy `.env.example` to `.env`, add a key, and delete `results/llm_cache`.

**Try the advisor:**

```
python -m project_a.advise --form '{"age": 32, "gross_salary": 1800000, "sec80c": 150000}'
python -m project_a.advise "Meri salary 85k per month hai, age 29, no investments"      # needs a key
```

## Where to look

| Question | File |
|---|---|
| Results and design, Project A | [RESULTS_A.md](RESULTS_A.md) |
| Results and design, Project B | [RESULTS_B.md](RESULTS_B.md) |
| Why each part is a rule, an LLM or both | [DECISION_MATRIX.md](DECISION_MATRIX.md) |
| How AI was used, and where it was wrong | [AI_USAGE.md](AI_USAGE.md) |
| The law, as data with a clause on every number | `project_a/rules/` |
| The tax engine | `project_a/engine/rules_engine.py` |
| The parser: LLM labels, code decides | `project_a/parser/parse.py` |
| The LLM-compiled rules, raw and reviewed | `project_a/llm/compiled/` |
| The three detector families | `project_b/detectors/` |
| Fault styles the detectors had never seen | `project_b/unseen.py` |
| The shipped pipeline | `project_b/pipeline/hybrid.py` |

The Markdown files in this folder are generated from `reports/` and `results/`. Edit the templates, not the copies.
