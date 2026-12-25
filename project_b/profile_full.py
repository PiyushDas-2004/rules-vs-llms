"""Count real quality problems across ALL 2023 requests, using NYC Open Data's query API.

The server does the counting, so the figures cover every row and not just our sample.
Answers are saved to results/b_profile_full.json with the exact query, and reused on re-runs.

  python -m project_b.profile_full
"""
from __future__ import annotations

import time
import requests

from common.results import RESULTS, load, save

URL = "https://data.cityofnewyork.us/resource/erm2-nwe9.json"
Y = "created_date >= '2023-01-01T00:00:00' AND created_date < '2024-01-01T00:00:00'"


def count(cond: str) -> str:
    return f"SELECT count(*) AS n WHERE {Y} AND {cond}"


QUERIES = {
    "total_rows": f"SELECT count(*) AS n WHERE {Y}",
    "closed_before_created": count("closed_date < created_date"),
    "closed_same_second_as_created": count("closed_date = created_date"),
    "status_closed_without_closed_date": count("status = 'Closed' AND closed_date IS NULL"),
    "closed_date_but_status_not_closed": count("closed_date IS NOT NULL AND status != 'Closed'"),
    "zip_missing": count("incident_zip IS NULL"),
    "zip_not_five_characters": count("incident_zip IS NOT NULL AND incident_zip NOT LIKE '_____'"),
    "borough_missing_or_unspecified": count("(borough IS NULL OR borough = 'Unspecified')"),
    "coordinates_missing": count("latitude IS NULL"),
    "descriptor_missing": count("descriptor IS NULL"),
    "resolution_missing_on_closed": count("status = 'Closed' AND resolution_description IS NULL"),
    "closed_but_text_says_still_open":
        count("status = 'Closed' AND resolution_description LIKE 'The following complaint conditions are still open%'"),
    "pending_but_text_says_repaired":
        count("status = 'Pending' AND resolution_description LIKE '%inspected this complaint and repaired the problem%'"),
    "resolution_text_garbled": count("(resolution_description LIKE '%\u00e2%' OR resolution_description LIKE '%\u00c2%')"),
    "created_exactly_midnight": count("date_trunc_ymd(created_date) = created_date"),
    "closed_exactly_midnight": count("date_trunc_ymd(closed_date) = closed_date"),
    "by_status": f"SELECT status, count(*) AS n WHERE {Y} GROUP BY status ORDER BY n DESC",
    "by_borough": f"SELECT borough, count(*) AS n WHERE {Y} GROUP BY borough ORDER BY n DESC",
    "by_agency": f"SELECT agency, agency_name, count(*) AS n WHERE {Y} GROUP BY agency, agency_name ORDER BY n DESC LIMIT 200",
    "closed_before_created_by_agency":
        f"SELECT agency, count(*) AS n WHERE {Y} AND closed_date < created_date GROUP BY agency ORDER BY n DESC",
    "midnight_created_by_agency":
        f"SELECT agency, count(*) AS n WHERE {Y} AND date_trunc_ymd(created_date) = created_date GROUP BY agency ORDER BY n DESC",
    "zip_by_borough":
        f"SELECT incident_zip, borough, count(*) AS n WHERE {Y} AND incident_zip IS NOT NULL GROUP BY incident_zip, borough ORDER BY n DESC LIMIT 5000",
    "blanks_by_day_and_agency":
        "SELECT date_trunc_ymd(created_date) AS day, agency, count(*) AS n, sum(case(incident_zip IS NULL, 1, true, 0)) AS incident_zip, "
        "sum(case(descriptor IS NULL, 1, true, 0)) AS descriptor, sum(case(latitude IS NULL, 1, true, 0)) AS latitude, "
        f"sum(case(resolution_description IS NULL, 1, true, 0)) AS resolution_description WHERE {Y} GROUP BY day, agency ORDER BY day, agency LIMIT 20000",
    "homeless_services_closed_without_date":
        "SELECT date_trunc_ym(created_date) AS month, count(*) AS n, sum(case(closed_date IS NULL, 1, true, 0)) AS no_closed_date "
        f"WHERE {Y} AND agency = 'DHS' AND status = 'Closed' GROUP BY month ORDER BY month",
    "distinct_texts_by_status": f"SELECT status, count(distinct resolution_description) AS n WHERE {Y} GROUP BY status ORDER BY n DESC",
    "distinct_descriptors_by_type": f"SELECT complaint_type, count(distinct descriptor) AS n WHERE {Y} GROUP BY complaint_type ORDER BY n DESC LIMIT 1000",
    "complaint_types": f"SELECT complaint_type, count(*) AS n WHERE {Y} GROUP BY complaint_type ORDER BY n DESC LIMIT 1000",
    "repeat_groups_same_second_place_and_type":
        f"SELECT created_date, complaint_type, descriptor, incident_address, count(*) AS n WHERE {Y} AND incident_address IS NOT NULL "
        "GROUP BY created_date, complaint_type, descriptor, incident_address HAVING n > 1 |> SELECT count(*) AS groups, sum(n) AS rows",
}


def main() -> None:
    saved = load("b_profile_full") if (RESULTS / "b_profile_full.json").exists() else {}
    for name, q in QUERIES.items():
        if name in saved and saved[name]["query"] == q and "rows" in saved[name]:
            continue
        t = time.time()
        try:
            r = requests.get(URL, params={"$query": q}, timeout=300)
            r.raise_for_status()
            saved[name] = {"query": q, "rows": r.json()}
            rows = r.json()
            print(f"{name}: {rows[0] if len(rows) == 1 else str(len(rows)) + ' groups'} ({time.time() - t:.0f}s)", flush=True)
        except requests.RequestException as err:
            saved[name] = {"query": q, "error": str(err)[:200]}
            print(f"{name}: FAILED {str(err)[:120]}", flush=True)
        save("b_profile_full", saved)


if __name__ == "__main__":
    main()
