"""Cross-workspace isolation: one visitor can never read or change another's records."""

from __future__ import annotations

from datetime import timedelta

from app.core.timeutil import utcnow

SECRET_TITLE = "Isolation marker record 7781"


def _create_marker(v):
    v.act_as("sup1")
    body = {
        "site_id": v.site_id("RSO"),
        "title": SECRET_TITLE,
        "category": "electrical",
        "description": "Only the first visitor should ever see this record.",
        "observed_at": (utcnow() - timedelta(minutes=10)).isoformat(),
    }
    return v.ok("post", "/hazards", body, status=201)


def test_second_visitor_cannot_read_first_visitors_record(new_visitor):
    first, second = new_visitor(), new_visitor()
    marker = _create_marker(first)
    assert second.get(f"/hazards/{marker['id']}").status_code == 404
    titles = [h["title"] for h in second.ok("get", "/hazards?page_size=100")["items"]]
    assert SECRET_TITLE not in titles
    hits = second.ok("get", f"/search?q={SECRET_TITLE[:20]}")
    assert hits == []


def test_second_visitor_cannot_change_or_link_to_first_visitors_record(new_visitor):
    first, second = new_visitor(), new_visitor()
    marker = _create_marker(first)
    hid = marker["id"]
    r = second.post(
        f"/hazards/{hid}/transitions",
        {"action": "start_review", "expected_version": marker["version"]},
    )
    assert r.status_code == 404
    r = second.patch(f"/hazards/{hid}", {"expected_version": 1, "title": "Hijacked title"})
    assert r.status_code == 404
    r = second.post(
        f"/hazards/{hid}/assessments",
        {"likelihood": 1, "severity": 1, "rationale": "Trying to rate it", "control_type": "ppe"},
    )
    assert r.status_code == 404
    r = second.post(
        "/actions",
        {
            "hazard_id": hid,
            "title": "Cross workspace action",
            "control_type": "ppe",
            "owner_id": second.persona_id("wrk1"),
            "due_date": utcnow().date().isoformat(),
        },
    )
    assert r.status_code == 404
    assert second.get(f"/audit/hazard/{hid}").status_code == 404
    assert first.get(f"/hazards/{hid}").json()["title"] == SECRET_TITLE


def test_exports_and_reports_are_workspace_scoped(new_visitor):
    first, second = new_visitor(), new_visitor()
    _create_marker(first)
    first_csv = first.get("/exports/hazards").text
    assert SECRET_TITLE in first_csv
    second_csv = second.get("/exports/hazards").text
    assert SECRET_TITLE not in second_csv
    report = second.ok("get", "/reports/hazards?page_size=100")
    assert all(SECRET_TITLE not in row for row in report["rows"])


def test_site_ids_from_another_workspace_are_rejected(new_visitor):
    first, second = new_visitor(), new_visitor()
    foreign_site = first.site_id("RSO")
    body = {
        "site_id": foreign_site,
        "title": "Record on foreign site",
        "category": "other",
        "description": "Should be rejected because the site belongs elsewhere.",
        "observed_at": (utcnow() - timedelta(minutes=10)).isoformat(),
    }
    r = second.post("/hazards", body)
    assert r.status_code == 422
    assert second.get(f"/sites/{foreign_site}").status_code == 404
    assert second.get(f"/dashboard?site_id={foreign_site}").status_code == 404
    assert second.get(f"/exports/hazards?site_id={foreign_site}").status_code in (200,)
    exported = second.get(f"/exports/hazards?site_id={foreign_site}").text
    assert "HAZ-" not in exported.split("Reference", 1)[1]


def test_notifications_are_private_to_recipient(new_visitor):
    first, second = new_visitor(), new_visitor()
    note = first.ok("get", "/notifications")["items"][0]
    assert second.post(f"/notifications/{note['id']}/read").status_code == 404
