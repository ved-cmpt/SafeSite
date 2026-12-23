"""Findings: server-computed evidence, versioning on refresh, source-change warning, isolation."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from app.models import Hazard
from app.research import catalog


def _research(visitor, **extra):  # type: ignore[no-untyped-def]
    body = {"source_type": "research", **extra}
    return visitor.ok("post", "/findings", body, status=201)


def test_research_finding_is_computed_on_the_server(visitor):
    hazards_before = visitor.ok("get", "/hazards?page_size=1&status=")["total"]
    actions_before = visitor.ok("get", "/actions?page_size=1&status=")["total"]
    f = _research(visitor, proposed_follow_up="Ask the publisher for illness type by year.")
    assert f["reference"] == "FND-0001"
    assert f["version"] == 1
    assert f["kind"] == "proposed_review"
    assert (f["numerator"], f["denominator"], f["share"]) == (93, 137, 67.9)
    assert f["filters"]["periods"] == ["2022", "2023", "2024"]
    assert f["source_version"] == catalog.get(None).version
    assert f["source_changed"] is False
    assert f["snapshot"]["observations"] == 137
    assert "Occupational disease or illness" in f["interpretation"]
    assert f["proposed_follow_up"] == "Ask the publisher for illness type by year."
    # Never creates hazards or actions.
    assert visitor.ok("get", "/hazards?page_size=1&status=")["total"] == hazards_before
    assert visitor.ok("get", "/actions?page_size=1&status=")["total"] == actions_before


def test_client_numbers_are_ignored_and_filters_are_validated(visitor):
    r = visitor.post("/findings", {"source_type": "research", "numerator": 999})
    assert r.status_code == 201 and r.json()["numerator"] == 93
    r = visitor.post("/findings", {"source_type": "research", "periods": ["2010", "2022"]})
    assert r.status_code == 422
    r = visitor.post("/findings", {"source_type": "research", "categories": []})
    assert r.status_code == 409  # nothing recorded in an empty selection
    r = visitor.post("/findings", {"source_type": "research", "site_id": visitor.site_id("RSO")})
    assert r.status_code == 422


def test_operational_finding_uses_demo_records_only(visitor):
    f = visitor.ok("post", "/findings", {"source_type": "operational"}, status=201)
    assert f["source_key"] == "demo-workspace"
    assert f["source_label"] == "Demo workspace records (fictional)"
    assert f["snapshot"]["synthetic"] is True
    dash = visitor.ok("get", "/dashboard")
    totals = {c["category"]: c["count"] for c in dash["hazard_category_totals"]}
    assert f["denominator"] == sum(totals.values())
    assert f["numerator"] == max(totals.values())


def test_edit_refresh_and_source_change_warning(visitor, db):
    f = visitor.ok("post", "/findings", {"source_type": "operational"}, status=201)
    edited = visitor.ok(
        "patch",
        f"/findings/{f['id']}",
        {"expected_revision": 1, "interpretation": "Falls dominate the reports this quarter."},
    )
    assert edited["revision"] == 2
    stale = visitor.patch(f"/findings/{f['id']}", {"expected_revision": 1, "title": "Other"})
    assert stale.status_code == 409

    # The underlying demo records change: the finding warns, its snapshot does not move.
    visitor.ok(
        "post",
        "/hazards",
        {
            "site_id": visitor.site_id("RSO"),
            "title": "Unsecured ladder at the east stair",
            "category": "fall",
            "location": "East stair",
            "description": "Ladder not tied off at the top landing.",
            "observed_at": f["snapshot"]["as_of"],
            "submit": True,
        },
        status=201,
    )
    again = visitor.ok("get", f"/findings/{f['id']}")
    assert again["source_changed"] is True
    assert again["snapshot"] == f["snapshot"]

    refreshed = visitor.ok(
        "post", f"/findings/{f['id']}/refresh", {"expected_revision": 2}, status=201
    )
    assert refreshed["reference"] == f["reference"]
    assert refreshed["version"] == 2
    assert refreshed["source_changed"] is False
    assert refreshed["denominator"] == f["denominator"] + 1
    assert [v["version"] for v in refreshed["versions"]] == [2, 1]
    old = visitor.ok("get", f"/findings/{f['id']}")
    assert old["status"] == "superseded" and old["is_latest"] is False
    assert (
        visitor.patch(
            f"/findings/{f['id']}", {"expected_revision": 2, "title": "Late edit"}
        ).status_code
        == 409
    )
    history = visitor.ok("get", f"/audit/finding/{refreshed['id']}")
    assert [e["action"] for e in history] == ["refreshed"]
    listed = visitor.ok("get", "/findings")
    assert [x["version"] for x in listed] == [2]
    assert len(visitor.ok("get", "/findings?include_superseded=true")) == 2
    assert db.query(Hazard).count() > 0


def test_research_source_version_change_is_flagged(visitor, tmp_path, monkeypatch):
    f = _research(visitor)
    # Simulate a re-import that changed the snapshot file.
    src = catalog.DATA_DIR
    copy = tmp_path / "data"
    shutil.copytree(src, copy)
    snap = copy / "ab-construction-fatalities-by-type" / "snapshot.csv"
    snap.write_text(snap.read_text(encoding="utf-8").replace(",38,", ",39,"), encoding="utf-8")
    prov = copy / "ab-construction-fatalities-by-type" / "provenance.json"
    meta = json.loads(prov.read_text(encoding="utf-8"))
    prov.write_text(json.dumps(meta), encoding="utf-8")
    monkeypatch.setattr(catalog, "DATA_DIR", Path(copy))
    catalog.datasets.cache_clear()
    try:
        again = visitor.ok("get", f"/findings/{f['id']}")
        assert again["source_changed"] is True
        assert again["numerator"] == 93  # the saved version keeps its numbers
        new = visitor.ok(
            "post", f"/findings/{f['id']}/refresh", {"expected_revision": 1}, status=201
        )
        assert new["numerator"] == 94 and new["version"] == 2
    finally:
        catalog.datasets.cache_clear()


@pytest.mark.parametrize("persona", ["wrk1", "admin"])
def test_only_reviewers_save_findings(visitor, persona):
    visitor.act_as(persona)
    r = visitor.post("/findings", {"source_type": "research"})
    assert r.status_code == 403


def test_findings_are_private_to_the_workspace(visitor, new_visitor):
    f = _research(visitor)
    other = new_visitor()
    assert other.get(f"/findings/{f['id']}").status_code == 404
    assert other.ok("get", "/findings") == []
    assert other.post(f"/findings/{f['id']}/refresh", {"expected_revision": 1}).status_code == 404
    assert other.get(f"/audit/finding/{f['id']}").status_code == 404


def test_me_lists_the_walkthrough(visitor):
    w = visitor.me["walkthrough"]
    assert w["start_inspection_id"] and w["start_action_id"] and w["example_inspection_id"]
    assert visitor.me["permissions"]["save_findings"] is True
