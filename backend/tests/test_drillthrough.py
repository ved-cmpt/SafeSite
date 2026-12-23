"""Every dashboard segment opens exactly the records it counted, with the same filters.

Also checks that research activity never changes operational metrics or records.
"""

from __future__ import annotations

from typing import Any


def _total(visitor: Any, path: str) -> int:
    return int(visitor.ok("get", path + "&page_size=1")["total"])


def test_dashboard_segments_match_their_record_lists(visitor):
    d = visitor.ok("get", "/dashboard")
    f = d["filters"]
    span = f"from={f['from']}&to={f['to']}"
    for row in d["hazard_category_totals"]:
        listed = _total(visitor, f"/hazards?status=reported&category={row['category']}&{span}")
        assert listed == row["count"], row
    assert _total(visitor, f"/hazards?status=reported&{span}") == d["period"]["hazards_reported"]
    for band in d["risk_distribution"]["bands"]:
        listed = _total(visitor, f"/hazards?status=rated_scope&risk_band={band['band']}&{span}")
        assert listed == band["count"], band
    unassessed = _total(visitor, f"/hazards?status=rated_scope&risk_band=unassessed&{span}")
    assert unassessed == d["risk_distribution"]["unassessed"]
    for kind, count in d["period"]["incidents_by_kind"].items():
        assert _total(visitor, f"/incidents?status=reported&kind={kind}&{span}") == count, kind
    assert (
        _total(visitor, f"/incidents?status=reported&{span}") == d["period"]["incidents_reported"]
    )


def test_segments_match_with_a_site_and_narrower_period(visitor):
    site = visitor.site_id("RSO")
    d = visitor.ok("get", f"/dashboard?site_id={site}")
    f = d["filters"]
    start = d["incidents_over_time"][-6]["week"]
    narrow = visitor.ok("get", f"/dashboard?site_id={site}&from={start}&to={f['to']}")
    span = f"site_id={site}&from={start}&to={f['to']}"
    for row in narrow["hazard_category_totals"]:
        listed = _total(visitor, f"/hazards?status=reported&category={row['category']}&{span}")
        assert listed == row["count"]
    for kind, count in narrow["period"]["incidents_by_kind"].items():
        assert _total(visitor, f"/incidents?status=reported&kind={kind}&{span}") == count


def test_research_never_changes_operational_metrics(visitor):
    before = visitor.ok("get", "/dashboard")
    hazards_before = _total(visitor, "/hazards?status=")
    visitor.ok("get", "/research/summary?periods=2006,2007,2008")
    visitor.ok("post", "/findings", {"source_type": "research"}, status=201)
    after = visitor.ok("get", "/dashboard")
    for key in ("backlog", "period", "risk_distribution", "hazard_category_totals"):
        assert after[key] == before[key], key
    assert _total(visitor, "/hazards?status=") == hazards_before


def test_incidents_filter_by_occurrence_or_report_date(visitor):
    site = visitor.site_id("RSO")
    created = visitor.ok(
        "post",
        "/incidents",
        {
            "site_id": site,
            "kind": "near_miss",
            "title": "Dropped tool from the level 3 deck",
            "location": "Level 3",
            "summary": "A wrench fell to the ground floor inside the exclusion zone.",
            "occurred_at": "2026-01-05T15:00:00Z",
            "submit": True,
        },
        status=201,
    )
    assert created["occurred_at"][:10] == "2026-01-05"
    assert created["reported_at"][:10] != "2026-01-05"
    window = "from=2026-01-05&to=2026-01-05&status="
    by_occurrence = visitor.ok("get", f"/incidents?{window}")
    assert created["id"] in [i["id"] for i in by_occurrence["items"]]
    by_report = visitor.ok("get", f"/incidents?{window}&date_basis=reported")
    assert created["id"] not in [i["id"] for i in by_report["items"]]
    assert visitor.get("/incidents?date_basis=closed").status_code == 422
