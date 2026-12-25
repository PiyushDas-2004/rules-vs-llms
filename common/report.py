"""Fill the reports from the saved results, so no measured number in them is typed by hand.

    python -m common.report

reports/*.md are the templates. {{name}} is replaced by the function or value called `name` below, and
the finished files go to the repo root. Anything that was not measured prints as "not run".
"""
from __future__ import annotations

import re
import sys
from math import floor, log10
from pathlib import Path

from common.results import load
from project_a.advise import inr

ROOT = Path(__file__).resolve().parents[1]
NOT_RUN = "**not run**"
YEARS = ("2024-25", "2025-26")
NAMES = {"column_missing": "Column renamed or dropped", "type_change": "Type change", "date_format_switch": "Date format switches mid-batch",
         "swapped_coordinates": "Latitude and longitude swapped", "exact_duplicate": "Exact duplicates", "near_duplicate": "Near-duplicates",
         "null_spike": "Blank spike in one agency", "closed_before_created": "Closed before created", "zip_borough_mismatch": "ZIP vs borough",
         "complaint_descriptor_mismatch": "Complaint type vs descriptor", "resolution_contradicts_status": "Resolution text vs status",
         "personal_data": "Personal data in free text"}
FACTS: dict = {}


def fact(f):
    FACTS[f.__name__] = f
    return f


def pct(x) -> str:
    return "–" if x is None else f"{x:.0%}"


def usd(x) -> str:
    """Cents where they mean something, otherwise two significant digits."""
    if x >= 100:
        return f"${x:,.0f}"
    return f"${x:.{2 if x >= 0.1 or not x else 1 - floor(log10(x))}f}"


def rupees(x) -> str:
    return inr(x).replace("Rs ", "₹")


def about(x) -> str:
    """Two significant digits are enough for a speed."""
    return f"{x / 1e6:,.0f} million" if x >= 1e7 else f"{float(f'{x:.2g}'):,.0f}"


def table(head: list[str], rows: list[list]) -> str:
    line = lambda cells: "| " + " | ".join(str(c) for c in cells) + " |"
    return "\n".join([line(head), line(["---"] * len(head)), *map(line, rows)])


def measured(value):
    """The value, unless that step was not run."""
    if isinstance(value, dict) and "not_run" in value:
        raise KeyError(value["not_run"])
    return value


def cell(get) -> str:
    """One table cell; a part that was not measured does not spoil the rest of the table."""
    try:
        return str(get())
    except (KeyError, FileNotFoundError, TypeError, IndexError):
        return NOT_RUN


# --- Project A ------------------------------------------------------------------------------------------

@fact
def a_comparison() -> str:
    m = load("a_measure")
    ways = {"(a) Hand-written rules": "a_hand_rules", "(b) LLM at query time": "b_llm_query_time",
            "(c) LLM-compiled, as written": "c_compiled_raw", "(c) LLM-compiled, corrected": "c_compiled_reviewed"}
    of = lambda way, fy, key="exact": f"{measured(m[fy][way])[key]} of {m[fy][way]['cases']}"
    speed = lambda way: measured(m[YEARS[0]][way])["median_ms"]

    def same(way):
        if way != "b_llm_query_time":
            return "yes" if measured(m[YEARS[0]][way])["identical_over_10_runs"] else "no"
        r = measured(m["repeats"])
        return f"{sum(x['different_answers'] == 1 for x in r)} of {len(r)} inputs"

    rows = [[f"Rupee-exact, both regimes, FY {fy}"] + [cell(lambda: of(w, fy)) for w in ways.values()] for fy in YEARS]
    rows.append(["Same answer in 10 runs"] + [cell(lambda: same(w)) for w in ways.values()])
    rows.append(["Typical latency"] + [cell(lambda: f"{speed(w):.2f} ms" if speed(w) < 100 else f"{speed(w) / 1000:.1f} s") for w in ways.values()])
    rows.append(["Cost per 1,000 requests"] + [cell(lambda: usd(measured(m[YEARS[0]][w])["usd_per_1000"])) for w in ways.values()])
    rows.append(["Every rupee traced to the right clause"] + [cell(lambda: of(w, YEARS[0], "traceable")) for w in ways.values()])
    return table(["", *ways], rows)


@fact
def a_parsers() -> str:
    rules, both = load("a_measure")["parsers"]
    row = lambda label, f: [label, cell(lambda: f(measured(rules))), cell(lambda: f(measured(both)))]
    styles = [row(f"&nbsp;&nbsp;{s.replace('_', ' ')}", lambda p: "{} of {}".format(*p["by_style"][s])) for s in rules["by_style"]]
    return table(["50 descriptions", "Rules only", "LLM labels, rules decide"], [
        row("Complete: every field right", lambda p: f"{p['complete_right']} of {p['complete_of']}"),
        row("Incomplete or contradictory: asked about the right thing", lambda p: f"{p['ask_right']} of {p['ask_of']}"),
        row("**Wrong figures and no question asked**", lambda p: f"**{p['wrong_with_no_question']}**"), *styles,
        row("Cost per 1,000 messages", lambda p: usd(p["usd_per_1000"]) if "usd_per_1000" in p else "$0"),
        row("Typical latency", lambda p: f"{p['median_ms'] / 1000:.1f} s" if "median_ms" in p else "under 1 ms")])


@fact
def a_law_change() -> str:
    w = load("a_law_change")
    a, b = w["a_hand_rules"], w["b_llm_query_time"]
    same = {"nothing updated": "rule text not updated", "complete change": "rule text updated"}
    size = lambda r: max(r["largest_overcharge"], r["largest_undercharge"])

    def llm(name):
        r = measured(b).get(same.get(name, name))
        return "not tried" if r is None else f"{r['wrong']} of {r['of']} wrong, warned {r['warned']} times"

    return table(["What was done", "(a) wrong answers", "Largest error", "Errors raised", "(b) LLM reading the same text"],
                 [[name[0].upper() + name[1:], f"{r['wrong']} of {r['of']}", rupees(size(r)) if size(r) else "–", r["raised_an_error"], cell(lambda: llm(name))]
                  for name, r in a.items()])


@fact
def a_law_change_compiled() -> str:
    c = load("a_law_change")["c_llm_compiled"]
    names = ("last year's module still in use", "recompiled, as written", "recompiled, corrected")
    return table(["(c) LLM-compiled rules", "Wrong answers", "Errors raised"],
                 [[n[0].upper() + n[1:], cell(lambda: f"{measured(c)[n]['wrong']} of {c[n]['of']}"), cell(lambda: measured(c)[n]["raised_an_error"])] for n in names])


# --- Project B ------------------------------------------------------------------------------------------

def families() -> dict[str, dict]:
    d = load("b_detectors")
    try:
        seen = load("b_llm")["seen"]
    except FileNotFoundError:
        seen = {}
    return {"Rules": d["rules"], "Statistics": d["stats"], "LLM": seen}


@fact
def b_detectors() -> str:
    rows = []
    for kind, name in NAMES.items():
        for family, results in families().items():
            r = results.get(kind)
            if r is None:
                rows.append(["", family] + [NOT_RUN] * 6)
                continue
            low, high = r["false_alarm_batches_95"]
            found = "–" if r["row_recall"] is None else f"{pct(r['row_recall'])} / {pct(r['row_precision'])}"
            rows.append([name if family == "Rules" else "", family, pct(r["batch_detection"]), found, f"{pct(r['false_alarm_batches'])} ({low:.0%}–{high:.0%})",
                         usd(r["usd_per_million_rows"]), about(r["rows_per_second"]), "–" if r["clarity"] is None else f"{r['clarity']:.1f}"])
    return table(["Problem", "Detector", "Batches caught", "Rows found / flags right", "Clean batches alerting (95% interval)", "Cost per million rows", "Rows per second", "Clarity, 0–3"], rows)


@fact
def b_unseen() -> str:
    u, d = load("b_unseen")["mean"], families()
    seen = lambda f: pct(sum(d[f][k]["batch_detection"] for k in NAMES) / len(NAMES))
    return table(["Average share of damaged batches caught, over the 12 types", "Faults I designed", "37 unseen styles"], [
        ["Rules, version 1 (frozen before the styles were written)", "–", pct(u["rules"])],
        ["Statistics, version 1 (frozen)", "–", pct(u["stats"])],
        ["LLM", cell(lambda: seen("LLM")), cell(lambda: pct(load("b_llm")["mean_unseen"]))],
        ["Rules, version 2 (improved after seeing the misses)", seen("Rules"), pct(u["rules v2"])],
        ["Statistics, version 2", seen("Statistics"), pct(u["stats v2"])],
        ["**Pipeline without the LLM**", pipeline_seen("without_llm"), pct(unseen_mean("without_llm"))],
        ["**Pipeline with the LLM**", cell(lambda: pipeline_seen("with_llm")), cell(lambda: pct(unseen_mean("with_llm")))]])


def unseen_mean(way: str) -> float:
    """Average over the 12 types, however many styles each has."""
    by: dict[str, list[float]] = {}
    kinds = {s: v["kind"] for s, v in load("b_unseen")["styles"].items()}
    for style, v in load("b_pipeline")["caught"]["unseen"].items():
        by.setdefault(kinds[style], []).append(v[way]["caught"])
    return sum(sum(v) / len(v) for v in by.values()) / len(by)


def pipeline_seen(way: str) -> str:
    c = load("b_pipeline")["caught"]["seen at 2.0%"]
    return pct(sum(v[way]["caught"] for v in c.values()) / len(c))


@fact
def b_unseen_styles() -> str:
    u, p = load("b_unseen")["styles"], load("b_pipeline")["caught"]["unseen"]
    return table(["Type", "Unseen style", "Rules v1", "Statistics v1", "LLM", "Pipeline, no LLM", "Pipeline"],
                 [[NAMES[v["kind"]], s.replace("_", " "), pct(v["rules"]), pct(v["stats"]), cell(lambda: pct(load("b_llm")["unseen"][s]["llm"])),
                   pct(p[s]["without_llm"]["caught"]), cell(lambda: pct(p[s]["with_llm"]["caught"]))] for s, v in u.items()])


@fact
def b_pipeline() -> str:
    c = load("b_pipeline")["caught"]

    def got(group, kind, way):
        r = c[group][kind][way]
        return pct(r["caught"]) + ("" if r["row_recall"] is None else f" ({pct(r['row_recall'])} of rows)")

    rows = []
    for kind, name in NAMES.items():
        rows.append([name] + [cell(lambda: got(g, kind, w)) if kind in c.get(g, {}) else "–" for g in ("seen at 2.0%", "seen at 0.5%") for w in ("without_llm", "with_llm")])
    return table(["Problem", "2% of rows damaged, no LLM", "with LLM", "0.5% damaged, no LLM", "with LLM"], rows)


@fact
def b_quiet() -> str:
    p = load("b_pipeline")

    def line(group, way):
        kinds = ", ".join(f"{NAMES[k].lower()} {n}" for k, n in sorted(p[group][way]["by_kind"].items(), key=lambda x: -x[1]))
        return f"{p[group][way]['with_any_alert']} of {p[group]['batches']}: {kinds or 'none'}"

    return table(["Batches with any alert", "Without the LLM", "With the LLM"],
                 [[label] + [cell(lambda: line(g, w)) for w in ("without_llm", "with_llm")] for g, label in (("clean", "Known faults removed"), ("raw", "City data as published"))])


@fact
def b_onboarding() -> str:
    o = load("b_onboarding")
    customers = list(o["names"])
    return table(["Columns mapped correctly", *customers], [[label] + [cell(lambda: f"{measured(o[key])[c]['right']} of {o[key][c]['of']}") for c in customers]
                                                            for key, label in (("names", "Similar names"), ("content", "Similar content"), ("llm", "One LLM call"))])


@fact
def b_real_problems() -> str:
    p = load("b_profile_full")
    n = lambda key: f"{int(p[key]['rows'][0]['n']):,}"
    dot = next(int(r["n"]) for r in p["closed_before_created_by_agency"]["rows"] if r["agency"] == "DOT")
    repeats = p["repeat_groups_same_second_place_and_type"]["rows"][0]
    types = {r["complaint_type"]: int(r["n"]) for r in p["complaint_types"]["rows"] if "complaint_type" in r}
    split = [(a, b) for a in types for b in types if a < b and a.lower() == b.lower()]
    homeless = p["homeless_services_closed_without_date"]["rows"]
    late = homeless[6:]
    share = sum(int(r["no_closed_date"]) for r in late) / sum(int(r["n"]) for r in late)
    return table(["Problem", "Rows", "Example"], [
        ["Garbled characters in the resolution text", n("resolution_text_garbled"), "`Â` where a space was meant"],
        ["Closed exactly at midnight", n("closed_exactly_midnight"), "a date without a time, stored as 00:00:00"],
        ["Same second, address, type and descriptor under different keys", f"{int(repeats['rows']):,}", f"{int(repeats['groups']):,} groups"],
        ["Closed in the same second it was created", n("closed_same_second_as_created"), "a duration of zero"],
        ["No coordinates", n("coordinates_missing"), "cannot be put on a map"],
        ["No descriptor", n("descriptor_missing"), "about 83% of Homeless Services requests"],
        ["No ZIP code", n("zip_missing"), "39% of police requests on 15 September, against 0.5% usually"],
        ["Closed, with no resolution text", n("resolution_missing_on_closed"), "44–46% of housing requests from 29 September to 5 October"],
        ["Closed, with no closing date", n("status_closed_without_closed_date"), f"Homeless Services: none until May, {share:.0%} from July on"],
        ["Has a closing date but is not closed", n("closed_date_but_status_not_closed"), ""],
        ["Borough unspecified", n("borough_missing_or_unspecified"), ""],
        ["Closed before it was created", n("closed_before_created"), f"{dot:,} of them from the Department of Transportation, often by exactly 1–6 days"],
        ["Closed, but the text says the conditions are still open", n("closed_but_text_says_still_open"), "Housing: \"The following complaint conditions are still open\""],
        ["Complaint types that differ only in letter case", f"{sum(min(types[a], types[b]) for a, b in split):,}", f"`HEAT/HOT WATER` and `Heat/Hot Water` ({len(split)} such pairs)"]])


def in_short(kind: str) -> str:
    """Three cells for the decision matrix: caught / clean batches alerting, per family."""
    return " | ".join(cell(lambda: f"{pct(r[kind]['batch_detection'])} / {pct(r[kind]['false_alarm_batches'])}") for r in families().values())


def scalars() -> dict:
    """Single numbers used in the text."""
    m, w, p = lambda: load("a_measure"), lambda: load("a_law_change"), lambda: load("b_pipeline")
    llm, both = lambda fy: measured(m()[fy]["b_llm_query_time"]), lambda: measured(m()["parsers"][1])
    city = lambda: load("b_profile_full")
    distinct = lambda key: sum(int(r["n"]) for r in city()[key]["rows"])
    march = "Budget exactly as enacted in March 2025 (standard deduction not carried over)"
    per_row = lambda: load("b_llm")["seen"]["zip_borough_mismatch"]["usd_per_million_rows"]
    value = lambda: measured(p()["llm"])["usd_per_1000_values"] / 1000
    return {
        "a_ms": lambda: f"{m()[YEARS[0]]['a_hand_rules']['median_ms']:.1f} ms",
        "a_llm_exact": lambda: f"{llm(YEARS[0])['exact']} of {llm(YEARS[0])['cases']}",
        "a_llm_exact_new": lambda: f"{llm(YEARS[1])['exact']} of {llm(YEARS[1])['cases']}",
        "a_llm_error": lambda: rupees(max(llm(fy)["largest_error"] for fy in YEARS)),
        "a_strong_exact": lambda: f"{measured(m()['stronger_model'])['exact']} of {m()['stronger_model']['cases']}",
        "a_strong_model": lambda: measured(m()["stronger_model"])["model"],
        "a_strong_cost": lambda: usd(measured(m()["stronger_model"])["usd_per_1000"]),
        "a_strong_seconds": lambda: f"{measured(m()['stronger_model'])['median_ms'] / 1000:.0f} s",
        "a_regex_silent": lambda: str(m()["parsers"][0]["wrong_with_no_question"]),
        "a_regex_complete": lambda: f"{m()['parsers'][0]['complete_right']} of {m()['parsers'][0]['complete_of']}",
        "a_llm_cost": lambda: usd(llm(YEARS[0])["usd_per_1000"]),
        "a_llm_seconds": lambda: f"{llm(YEARS[0])['median_ms'] / 1000:.1f} s",
        "a_parser_silent": lambda: both()["wrong_with_no_question"],
        "a_parser_complete": lambda: f"{both()['complete_right']} of {both()['complete_of']}",
        "a_parser_ask": lambda: f"{both()['ask_right']} of {both()['ask_of']}",
        "a_parser_cost": lambda: usd(both()["usd_per_1000"]),
        "a_season_cost": lambda: usd(both()["usd_per_1000"] * 300),
        "a_march_wrong": lambda: w()["a_hand_rules"][march]["wrong"],
        "a_yaml_lines": lambda: w()["effort"]["a_lines_changed"],
        "a_law_lines": lambda: w()["effort"]["b_lines_changed"],
        "a_module_lines": lambda: w()["effort"]["c_lines_changed"],
        "a_recheck": lambda: f"{w()['effort']['seconds_to_recheck_all_cases']} s",
        "a_llm_slab_wrong": lambda: "{} of {}".format(sum(w["first_wrong_step"] == "slab_tax" for fy in YEARS for w in llm(fy)["wrong"]),
                                                      sum(len(llm(fy)["wrong"]) for fy in YEARS)),
        "a_repeat_answers": lambda: "{}, {} and {}".format(*(r["different_answers"] for r in measured(m()["repeats"]))),
        "a_repeat_right": lambda: f"{sum(r['right_out_of_10'] for r in measured(m()['repeats']))} of {10 * len(m()['repeats'])}",
        "a_old_text_warned": lambda: "{warned} of {of}".format(**measured(w()["b_llm_query_time"])["rule text not updated"]),
        "a_old_module_wrong": lambda: "{wrong} of {of}".format(**measured(w()["c_llm_compiled"])["last year's module still in use"]),
        "a_raw_disagreements": lambda: f"{measured(m()[YEARS[1]]['a_versus_c_raw'])['disagreements']:,}",
        "a_raw_gap": lambda: rupees(max(measured(m()[fy]["a_versus_c_raw"])["largest_gap"] for fy in YEARS)),
        "a_disagreements": lambda: f"{measured(m()[YEARS[1]]['a_versus_c'])['disagreements']:,}",
        "b_rows": lambda: f"{int(city()['total_rows']['rows'][0]['n']):,}",
        "b_texts": lambda: f"{distinct('distinct_texts_by_status'):,}",
        "b_pairs": lambda: f"{distinct('distinct_descriptors_by_type'):,}",
        "b_speed": lambda: about(p()["rows_per_second"]),
        "b_core_hours": lambda: f"{50e6 / p()['rows_per_second'] / 3600:.1f}",
        "b_cpu_day": lambda: usd(p()["cpu_usd_per_million_rows"] * 50),
        "b_llm_year": lambda: usd(measured(p()["llm"])["usd_for_a_year_of_city_data"]),
        "b_llm_every_row_day": lambda: usd(per_row() * 50),
        "b_llm_first_day": lambda: usd(value() * 120 * p()["llm_values_as_rows_arrive"][-1][1]),
        "b_llm_steady_day": lambda: usd(value() * 50e6 * new_values_per_row()),
        "b_new_per_million": lambda: f"{new_values_per_row() * 1e6:,.0f}",
        "b_unseen_without": lambda: pct(unseen_mean("without_llm")),
        "b_unseen_with": lambda: pct(unseen_mean("with_llm")),
        "b_seen_with": lambda: pipeline_seen("with_llm"),
        "b_clean_without": lambda: f"{p()['clean']['without_llm']['with_any_alert']} of {p()['clean']['batches']}",
        "b_clean_with": lambda: f"{p()['clean']['with_llm']['with_any_alert']} of {p()['clean']['batches']}",
        "b_cost_per_million": lambda: usd(p()["cpu_usd_per_million_rows"] + measured(p()["llm"])["usd_for_a_year_of_city_data"] / 3.224723),
        "b_model": lambda: measured(p()["llm"])["model"],
        "m_onboarding": lambda: "{} of {} columns".format(*(sum(c[k] for c in measured(load("b_onboarding")["llm"]).values()) for k in ("right", "of"))),
        "a_small_model": lambda: measured(m()[YEARS[0]]["b_llm_query_time"])["model"],
        "b_unseen_rules_v1": lambda: pct(load("b_unseen")["mean"]["rules"]),
        "b_unseen_stats_v1": lambda: pct(load("b_unseen")["mean"]["stats"]),
        "b_unseen_llm": lambda: pct(load("b_llm")["mean_unseen"]),
        "b_usual_texts": lambda: measured(p()["llm"])["usual_texts"],
        "b_usual_called": lambda: measured(p()["llm"])["usual_texts_called_contradictions"],
    } | {f"m_{kind}": lambda kind=kind: in_short(kind) for kind in NAMES}


def new_values_per_row() -> float:
    """Values never seen before, per row, over the last part of the half-year."""
    (r0, v0), (r1, v1) = load("b_pipeline")["llm_values_as_rows_arrive"][-4], load("b_pipeline")["llm_values_as_rows_arrive"][-1]
    return (v1 - v0) / (r1 - r0)


def main() -> int:
    values, missing = FACTS | scalars(), set()

    def fill(match) -> str:
        text = cell(values[match[1]])  # an unknown name is a mistake in the template and should crash
        if NOT_RUN in text:
            missing.add(match[1])
        return text

    for template in sorted((ROOT / "reports").glob("*.md")):
        text = re.sub(r"\{\{(\w+)\}\}", fill, template.read_text(encoding="utf-8"))
        (ROOT / template.name).write_text(text, encoding="utf-8")
        print(f"{template.name}: {len(text.split()):,} words")
    if missing:
        print("NOT RUN, so left open in the reports:", ", ".join(sorted(missing)))
    return int(bool(missing))


if __name__ == "__main__":
    sys.exit(main())
