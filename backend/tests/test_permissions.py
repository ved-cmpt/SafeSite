"""Role and site authorization, checked on the server for every request."""

from __future__ import annotations

import pytest

from tests.fixtures import FixtureClient, build_fixture_workspace, hazard_payload


@pytest.fixture
def fx(app, db):
    fx = build_fixture_workspace(db)
    fx.clients = {key: FixtureClient(app, db, fx, key) for key in fx.users}
    return fx


def test_worker_sees_only_own_reports(fx):
    a = fx.clients["worker_a"]
    a2 = fx.clients["worker_a2"]
    mine = a.ok("post", "/hazards", hazard_payload(fx.sites["A"]), status=201)
    assert a2.get(f"/hazards/{mine['id']}").status_code == 404
    assert a2.ok("get", "/hazards")["total"] == 0
    assert a.ok("get", "/hazards")["total"] == 1


def test_worker_cannot_report_on_unassigned_site(fx):
    r = fx.clients["worker_a"].post("/hazards", hazard_payload(fx.sites["B"]))
    assert r.status_code == 422
    assert "site_id" in r.json()["field_errors"]


def test_archived_site_rejects_new_records(fx):
    r = fx.clients["sup_a"].post("/hazards", hazard_payload(fx.sites["Z"]))
    assert r.status_code == 422
    assert "archived" in r.json()["message"]


def test_supervisor_cannot_see_other_sites(fx):
    h = fx.clients["worker_b"].ok("post", "/hazards", hazard_payload(fx.sites["B"]), status=201)
    assert fx.clients["sup_a"].get(f"/hazards/{h['id']}").status_code == 404
    assert fx.clients["sup_b"].get(f"/hazards/{h['id']}").status_code == 200
    assert fx.clients["hse_ab"].get(f"/hazards/{h['id']}").status_code == 200


def test_worker_cannot_triage_or_assess(fx):
    h = fx.clients["worker_a"].ok("post", "/hazards", hazard_payload(fx.sites["A"]), status=201)
    w = fx.clients["worker_a"]
    r = w.post(f"/hazards/{h['id']}/transitions",
               {"action": "start_review", "expected_version": h["version"]})
    assert r.status_code == 403
    r = w.post(f"/hazards/{h['id']}/assessments", {"likelihood": 2, "severity": 2,
                                                  "rationale": "I want to rate this",
                                                  "control_type": "ppe"})
    assert r.status_code == 403
    assert h["allowed_transitions"] == []
    assert h["can_assess"] is False


def test_admin_cannot_make_safety_decisions(fx):
    h = fx.clients["sup_a"].ok("post", "/hazards", hazard_payload(fx.sites["A"]), status=201)
    admin = fx.clients["admin"]
    assert admin.get(f"/hazards/{h['id']}").status_code == 200
    r = admin.post(f"/hazards/{h['id']}/transitions",
                   {"action": "start_review", "expected_version": h["version"]})
    assert r.status_code == 403
    assert admin.post("/hazards", hazard_payload(fx.sites["A"])).status_code == 403


@pytest.mark.parametrize("key", ["worker_a"])
def test_workers_have_no_analytics_or_exports(fx, key):
    c = fx.clients[key]
    assert c.get("/dashboard").status_code == 403
    assert c.get("/reports/hazards").status_code == 403
    assert c.get("/exports/actions").status_code == 403
    assert c.get("/inspection-templates").status_code == 403


def test_only_admin_manages_sites_and_users(fx):
    body = {"code": "NEW1", "name": "New fixture site", "location": "Fictional"}
    for key in ("worker_a", "sup_a", "hse_ab"):
        assert fx.clients[key].post("/sites", body).status_code == 403
    site = fx.clients["admin"].ok("post", "/sites", body, status=201)
    assert site["code"] == "NEW1"
    r = fx.clients["hse_ab"].patch(f"/users/{fx.users['worker_a'].id}", {"active": False})
    assert r.status_code == 403
    users = fx.clients["admin"].ok("patch", f"/users/{fx.users['worker_a'].id}",
                                   {"site_ids": [str(fx.sites["A"].id), str(fx.sites["B"].id)]})
    worker = next(u for u in users if u["id"] == str(fx.users["worker_a"].id))
    assert len(worker["site_ids"]) == 2


def test_archiving_a_site_keeps_history(fx):
    admin = fx.clients["admin"]
    h = fx.clients["sup_a"].ok("post", "/hazards", hazard_payload(fx.sites["A"]), status=201)
    site = admin.ok("get", f"/sites/{fx.sites['A'].id}")
    archived = admin.ok("patch", f"/sites/{fx.sites['A'].id}",
                        {"expected_version": site["version"], "status": "archived"})
    assert archived["status"] == "archived"
    assert fx.clients["sup_a"].get(f"/hazards/{h['id']}").status_code == 200
    r = fx.clients["sup_a"].post("/hazards", hazard_payload(fx.sites["A"]))
    assert r.status_code == 422


def test_template_management_is_hse_or_admin(fx):
    body = {"title": "Fixture template", "items": [{"question": "Is the gate closed?",
                                                    "category": "Access"}]}
    assert fx.clients["sup_a"].post("/inspection-templates", body).status_code == 403
    assert fx.clients["hse_a"].post("/inspection-templates", body).status_code == 201


def test_audit_history_requires_access_to_the_record(fx):
    h = fx.clients["worker_b"].ok("post", "/hazards", hazard_payload(fx.sites["B"]), status=201)
    assert fx.clients["sup_a"].get(f"/audit/hazard/{h['id']}").status_code == 404
    events = fx.clients["sup_b"].ok("get", f"/audit/hazard/{h['id']}")
    assert events[0]["action"] == "created"


def test_me_reports_permissions_per_role(fx):
    assert fx.clients["worker_a"].ok("get", "/me")["permissions"]["triage"] is False
    assert fx.clients["sup_a"].ok("get", "/me")["permissions"]["verify_actions"] is False
    assert fx.clients["hse_a"].ok("get", "/me")["permissions"]["verify_actions"] is True
    assert fx.clients["admin"].ok("get", "/me")["permissions"]["manage_sites"] is True
