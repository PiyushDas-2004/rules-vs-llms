"""Rules, injector and pipeline on made-up rows, so these run without the downloaded sample or a key."""
import numpy as np
import pandas as pd
import pytest

from common.results import wilson
from project_b.detectors.improved import RulesV2, blank, one_letter_off
from project_b.detectors.llm_review import ItemReview
from project_b.detectors.rules import EMAIL, PHONE, Rules
from project_b.injector import inject
from project_b.pipeline import hybrid
from project_b.pipeline.hybrid import TextReview
from project_b.unseen import fingerprint

ROW_CHECKS = ("column_missing", "type_change", "date_format_switch", "swapped_coordinates", "exact_duplicate", "near_duplicate",
              "null_spike", "closed_before_created", "zip_borough_mismatch", "personal_data")


@pytest.fixture
def ref():
    n = 60
    return pd.DataFrame({
        "unique_key": np.arange(n), "agency": "NYPD", "complaint_type": "Noise", "descriptor": "Loud Music/Party",
        "created_date": [f"2023-03-01T{h % 24:02d}:{h % 60:02d}:00.000" for h in range(n)],
        "closed_date": [f"2023-03-02T{h % 24:02d}:{h % 60:02d}:00.000" for h in range(n)],
        "incident_zip": "10001", "borough": "MANHATTAN", "incident_address": [f"{i} MAIN STREET" for i in range(n)],
        "status": "Closed", "resolution_description": "Call the city on 212-639-9675.", "latitude": 40.7, "longitude": -74.0}).astype(
        {c: object for c in ("agency", "complaint_type", "descriptor", "created_date", "closed_date", "incident_zip", "borough",
                             "incident_address", "status", "resolution_description")})


def test_version_1_is_still_the_frozen_one():
    """Its unseen-style score means nothing if these files change. Improve improved.py instead."""
    assert fingerprint() == "ee443a84cde557fe"


@pytest.mark.parametrize("version", [Rules, RulesV2])
def test_clean_rows_raise_nothing(ref, version):
    for kind in ROW_CHECKS:
        assert not getattr(version(ref), kind)(ref).alert, kind


@pytest.mark.parametrize("version", [Rules, RulesV2])
def test_each_rule_points_at_the_damaged_row(ref, version):
    r, b = version(ref), ref.copy()
    b.loc[3, ["latitude", "longitude"]] = [-74.0, 40.7]
    b.loc[5, "closed_date"] = "2023-02-01T00:00:00.000"
    b.loc[7, "created_date"] = "03/01/2023 07:07:00 AM"
    b.loc[9, "borough"] = "BRONX"
    b.loc[11, "resolution_description"] = "Call back at 917-555-0143."
    assert list(r.swapped_coordinates(b).rows) == [3]
    assert list(r.closed_before_created(b).rows) == [5]
    assert list(r.date_format_switch(b).rows) == [7]
    assert list(r.zip_borough_mismatch(b).rows) == [9]
    assert list(r.personal_data(b).rows) == [11]


@pytest.mark.parametrize("version", [Rules, RulesV2])
def test_a_missing_column_does_not_crash_the_other_checks(ref, version):
    r, b = version(ref), ref.drop(columns=["closed_date", "borough"])
    assert "closed_date" in r.column_missing(b).message
    for kind in ROW_CHECKS:
        getattr(r, kind)(b)


@pytest.mark.parametrize("check, column, row, value", [
    ("swapped_coordinates", "longitude", 4, 74.0), ("swapped_coordinates", "latitude", 4, 0.0),
    ("closed_before_created", "closed_date", 6, "2099-03-01T06:06:00.000"), ("exact_duplicate", "unique_key", 8, 7),
    ("zip_borough_mismatch", "incident_zip", 2, "90210"), ("date_format_switch", "created_date", 1, "2023-01-03T01:01:00.000"),
    ("personal_data", "resolution_description", 5, "Ring 9175550143 after six.")])
def test_version_2_sees_what_version_1_missed(ref, check, column, row, value):
    b = ref.copy()
    b.loc[row, column] = value
    assert not getattr(Rules(ref), check)(b).alert
    assert list(getattr(RulesV2(ref), check)(b).rows) == [row]


def test_words_that_mean_blank():
    assert list(blank(pd.Series(["N/A", "", None, "Unknown", "None", "NONE", "10001", "Unspecified"], dtype=object))) == [True] * 6 + [False] * 2


@pytest.mark.parametrize("a, b, same", [("12 MAIN ST", "13 MAIN ST", True), ("12 MAIN ST", "121 MAIN ST", True), ("12 MAIN ST", "12 MAIN ST", False),
                                        ("12 MAIN ST", "21 MAIN ST", False), ("1 MAIN ST", "123 MAIN ST", False), ("", "1", True)])
def test_one_letter_off(a, b, same):
    assert one_letter_off(a, b) is one_letter_off(b, a) is same


@pytest.mark.parametrize("kind", ["date_format_switch", "swapped_coordinates", "closed_before_created", "resolution_contradicts_status", "personal_data"])
def test_the_injector_reports_exactly_the_rows_it_damaged(ref, kind):
    b, truth = inject(ref, kind, 0.1, np.random.default_rng(1))
    changed = (b.astype(str) != ref.astype(str)).any(axis=1)
    assert list(np.flatnonzero(changed)) == list(truth.rows)


@pytest.mark.parametrize("kind", ["exact_duplicate", "near_duplicate"])
def test_removing_the_reported_copies_gives_the_batch_back(ref, kind):
    b, truth = inject(ref, kind, 0.1, np.random.default_rng(1))
    left = b.drop(index=truth.rows).sort_values("unique_key").reset_index(drop=True)
    assert len(truth.rows) == 6 and left.astype(str).equals(ref.astype(str))


# --- the pipeline and its LLM stage ---------------------------------------------------------------------

HOTLINE = "You should contact the Federal Trade Commission at (202) 555-0142."
PRIVATE = "Call back at 917-555-0143 or write to jo@example.com."


@pytest.fixture
def pipe(ref, monkeypatch):
    monkeypatch.setattr(hybrid, "StatsV2", lambda ref: None)  # the text checks do not use it
    monkeypatch.setattr(hybrid, "BATCH", 30)
    return hybrid.Hybrid(ref)


def answers(pipe, **lists):
    """Stand in for the model. Returns the prompts it was sent."""
    sent = []

    def ask(task, prompt, schema):
        sent.append(prompt)
        return ItemReview(bad_items=[]) if schema is ItemReview else TextReview(**{"contradictions": [], "personal_data": [], "public_contacts": [], **lists})
    pipe.llm.ask = ask
    return sent


def rows_of(alerts, kind):
    return sorted(r for a in alerts if a.kind == kind for r in a.rows)


def test_contact_details_never_leave_the_machine(ref, pipe):
    b = ref.copy()
    b.loc[4, "resolution_description"] = PRIVATE
    sent = answers(pipe)
    pipe.enqueue(b)
    pipe.review()
    assert sent and not any("555-0143" in p or "jo@example" in p for p in sent)


def test_a_contact_alert_falls_only_if_the_text_names_the_organisation(ref, pipe):
    b = ref.copy()
    b.loc[4, "resolution_description"], b.loc[9, "resolution_description"] = HOTLINE, "Ring 917-555-0143."
    assert rows_of(pipe.judged(b), "personal_data") == [4, 9]  # both stand before the review
    pipe.enqueue(b)
    # A careless or manipulated answer that clears every item:
    answers(pipe, public_contacts=[{"item": i, "organisation": "Federal Trade Commission"} for i in (1, 2, 3)])
    pipe.review()
    assert rows_of(pipe.judged(b), "personal_data") == [9]


def test_wording_that_was_always_normal_here_raises_nothing(ref, pipe):
    answers(pipe, contradictions=[{"item": 1, "why": "says unfinished"}])
    pipe.enqueue(ref)
    pipe.review()
    assert rows_of(pipe.judged(ref), "resolution_contradicts_status") == []


def test_each_text_is_judged_once_and_blanks_never(ref, pipe):
    b = ref.copy()
    b.loc[:4, "resolution_description"] = ""
    b.loc[55:, "resolution_description"] = "An inspector is still to come."
    sent = answers(pipe, contradictions=[{"item": 1, "why": "says unfinished"}])
    for _ in range(3):
        pipe.enqueue(b)
        pipe.review()
    assert len(sent) == 1 and "\n2. " in sent[0] and "\n3. " not in sent[0]
    assert rows_of(pipe.judged(b), "resolution_contradicts_status") == list(range(55, 60))


def test_a_batch_with_a_damaged_column_never_reaches_the_llm(ref, pipe):
    pipe.enqueue(ref.assign(status=ref.status.map({"Closed": "3"}).astype(object)))
    pipe.enqueue(ref.rename(columns={"descriptor": "detail"}))
    assert not pipe.queue["text"] and not pipe.queue["pair"]


def test_an_unreadable_answer_leaves_the_text_in_the_queue(ref, pipe):
    pipe.llm.ask = lambda task, prompt, schema: None
    pipe.enqueue(ref)
    pipe.review()
    assert len(pipe.queue["text"]) == 1 and not pipe.verdicts


def test_contact_patterns():
    assert PHONE.search("(917) 555-0101") and EMAIL.search("a.b@example.com") and not PHONE.search("within 120 days")


def test_intervals():
    assert wilson(30, 30) == [0.8865, 1.0] and wilson(0, 0) == [0.0, 1.0]
