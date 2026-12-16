"""Incident closure gate and inspection rules (fail/N/A, versions, dispositions)."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.timeutil import utcnow
from tests.fixtures import FixtureClient, build_fixture_workspace, today


@pytest.fixture
def fx(app, db):
    fx = build_fixture_workspace(db)
    fx.clients = {k: FixtureClient(app, db, fx, k) for k in fx.users}
    return fx


def incident(fx, kind="near_miss", **extra):
    body = {
        "site_id": str(fx.sites["A"].id),
        "kind": kind,
        "title": "Pallet slid off the rack",
        "location": "Aisle 2",
        "occurred_at": (utcnow() - timedelta(hours=3)).isoformat(),
        "summary": "A pallet slid off the second rack level while unloading.",
        **extra,
    }
    return fx.clients["worker_a"].ok("post", "/incidents", body, status=201)


def step(fx, who, i, action, **extra):
    return fx.clients[who].post(
        f"/incidents/{i['id']}/transitions",
        {"action": action, "expected_version": i["version"], **extra},
    )


def to_investigation(fx, i):
    i = step(fx, "sup_a", i, "start_review").json()
    return step(fx, "sup_a", i, "start_investigation").json()


def with_summary(fx, i):
    return fx.clients["sup_a"].ok(
        "patch",
        f"/incidents/{i['id']}",
        {
            "expected_version": i["version"],
            "investigation_summary": "Pallet overhung the beam by about 150 mm; no beam locks.",
        },
    )


# ------------------------------------------------------------------ incidents


def test_submission_acknowledges_and_original_report_is_locked(fx):
    i = incident(fx)
    assert i["status"] == "submitted" and i["reported_at"] >= i["occurred_at"]
    r = fx.clients["sup_a"].patch(
        f"/incidents/{i['id']}", {"expected_version": i["version"], "summary": "Rewritten"}
    )
    assert r.status_code == 422
    assert "summary" in r.json()["field_errors"]


def test_injury_kind_text_is_validated_like_other_reports(fx):
    r = fx.clients["worker_a"].post(
        "/incidents",
        {
            "site_id": str(fx.sites["A"].id),
            "kind": "injury_illness",
            "title": "Cut",
            "occurred_at": utcnow().isoformat(),
            "summary": "short",
        },
    )
    assert r.status_code == 422


def test_require_action_needs_investigation_summary(fx):
    i = to_investigation(fx, incident(fx))
    r = step(fx, "sup_a", i, "require_action")
    assert r.status_code == 422
    assert "investigation_summary" in r.json()["field_errors"]


def test_closure_gate_requires_verified_actions(fx):
    i = with_summary(fx, to_investigation(fx, incident(fx)))
    i = step(fx, "sup_a", i, "require_action").json()
    r = step(fx, "sup_a", i, "request_verification")
    assert r.status_code == 409 and r.json()["code"] == "actions_required"

    a = fx.clients["sup_a"].ok(
        "post",
        "/actions",
        {
            "incident_id": i["id"],
            "title": "Fit beam locks in aisle 2",
            "control_type": "engineering",
            "owner_id": str(fx.users["worker_a"].id),
            "due_date": (today() + timedelta(days=3)).isoformat(),
        },
        status=201,
    )
    r = step(fx, "sup_a", i, "request_verification")
    assert r.status_code == 409 and r.json()["code"] == "actions_unresolved"

    w = fx.clients["worker_a"]
    a = w.ok(
        "post",
        f"/actions/{a['id']}/transitions",
        {"action": "start", "expected_version": a["version"]},
    )
    a = w.ok(
        "post",
        f"/actions/{a['id']}/transitions",
        {
            "action": "submit",
            "expected_version": a["version"],
            "completion_note": "Beam locks fitted on all bays in aisle 2.",
        },
    )
    fx.clients["hse_a"].ok(
        "post",
        f"/actions/{a['id']}/transitions",
        {"action": "verify", "expected_version": a["version"]},
    )
    i = fx.clients["sup_a"].ok("get", f"/incidents/{i['id']}")
    i = step(fx, "sup_a", i, "request_verification").json()
    assert i["status"] == "verification"
    assert step(fx, "sup_a", i, "close").status_code == 403
    closed = step(fx, "hse_a", i, "close")
    assert closed.status_code == 200 and closed.json()["status"] == "closed"


def test_no_action_required_is_hse_only_with_rationale(fx):
    i = with_summary(fx, to_investigation(fx, incident(fx)))
    assert (
        step(
            fx,
            "sup_a",
            i,
            "mark_no_action_required",
            reason="Supervisor thinks nothing is needed here",
        ).status_code
        == 403
    )
    r = step(fx, "hse_a", i, "mark_no_action_required", reason="Nothing")
    assert r.status_code == 422
    i = step(
        fx,
        "hse_a",
        i,
        "mark_no_action_required",
        reason="One-off event; the racking was replaced the same day.",
    ).json()
    assert i["status"] == "verification" and i["no_action_rationale"]
    closed = step(fx, "hse_a", i, "close").json()
    assert closed["status"] == "closed"
    reopened = step(fx, "hse_a", closed, "reopen", reason="New information from the client")
    assert reopened.json()["status"] == "investigation"
    assert reopened.json()["no_action_rationale"] == ""


def test_near_misses_are_filterable_separately(fx):
    incident(fx, kind="near_miss")
    incident(fx, kind="property_damage", title="Forklift hit a door frame")
    sup = fx.clients["sup_a"]
    assert sup.ok("get", "/incidents?kind=near_miss")["total"] == 1
    assert sup.ok("get", "/incidents?kind=property_damage,injury_illness")["total"] == 1


# ------------------------------------------------------------------ inspections


def template(fx):
    return fx.clients["hse_a"].ok(
        "post",
        "/inspection-templates",
        {
            "title": "Gate check",
            "items": [
                {"question": "Gate is closed and latched", "category": "Access"},
                {"question": "Signage is visible from the road", "category": "Signage"},
                {"question": "Visitor log is present", "category": "Records", "required": False},
            ],
        },
        status=201,
    )


def scheduled(fx, tpl):
    return fx.clients["sup_a"].ok(
        "post",
        "/inspections",
        {
            "site_id": str(fx.sites["A"].id),
            "template_id": tpl["id"],
            "inspector_id": str(fx.users["sup_a"].id),
            "area": "Main gate",
            "scheduled_for": today().isoformat(),
        },
        status=201,
    )


def ins_step(fx, who, ins, action):
    return fx.clients[who].post(
        f"/inspections/{ins['id']}/transitions",
        {"action": action, "expected_version": ins["version"]},
    )


def answer(fx, ins, n, result, notes="", who="sup_a"):
    item = ins["answers"][n]["item"]["id"]
    return fx.clients[who].put(
        f"/inspections/{ins['id']}/answers/{item}", {"result": result, "notes": notes}
    )


def test_fail_and_na_require_notes_and_submission_requires_required_items(fx):
    ins = ins_step(fx, "sup_a", scheduled(fx, template(fx)), "start").json()
    assert answer(fx, ins, 0, "fail").status_code == 422
    assert answer(fx, ins, 2, "na").status_code == 422
    ins = answer(fx, ins, 0, "fail", "Latch is broken").json()
    r = ins_step(fx, "sup_a", ins, "submit")
    assert r.status_code == 409 and r.json()["code"] == "required_items_unanswered"
    ins = answer(fx, ins, 1, "pass").json()
    ins = ins_step(fx, "sup_a", ins, "submit").json()
    assert ins["status"] == "submitted"
    assert ins["summary"]["pass_percentage"] == 50.0
    assert answer(fx, ins, 2, "pass").status_code == 409  # locked after submission


def test_workers_cannot_record_answers(fx):
    ins = ins_step(fx, "sup_a", scheduled(fx, template(fx)), "start").json()
    assert answer(fx, ins, 0, "pass", who="worker_a").status_code == 404


def test_review_requires_disposition_of_every_failure(fx):
    ins = ins_step(fx, "sup_a", scheduled(fx, template(fx)), "start").json()
    ins = answer(fx, ins, 0, "fail", "Latch is broken").json()
    ins = answer(fx, ins, 1, "fail", "Sign has fallen over").json()
    ins = ins_step(fx, "sup_a", ins, "submit").json()
    r = ins_step(fx, "hse_a", ins, "review")
    assert r.status_code == 409 and r.json()["code"] == "findings_undisposed"

    fail0, fail1 = ins["answers"][0], ins["answers"][1]
    action = fx.clients["sup_a"].ok(
        "post",
        "/actions",
        {
            "inspection_answer_id": fail0["id"],
            "title": "Repair the gate latch",
            "control_type": "engineering",
            "owner_id": str(fx.users["worker_a"].id),
            "due_date": (today() + timedelta(days=2)).isoformat(),
        },
        status=201,
    )
    assert action["source"]["type"] == "inspection"
    assert (
        fx.clients["sup_a"]
        .post(
            f"/inspections/{ins['id']}/answers/{fail1['item']['id']}/disposition",
            {"note": "Sign re-erected during the inspection."},
        )
        .status_code
        == 403
    )
    ins = fx.clients["hse_a"].ok(
        "post",
        f"/inspections/{ins['id']}/answers/{fail1['item']['id']}/disposition",
        {"note": "Sign re-erected during the inspection and checked."},
    )
    ins = ins_step(fx, "hse_a", ins, "review").json()
    assert ins["status"] == "reviewed"

    r = ins_step(fx, "hse_a", ins, "close")
    assert r.status_code == 409 and r.json()["code"] == "actions_unresolved"
    w, hse = fx.clients["worker_a"], fx.clients["hse_a"]
    action = w.ok(
        "post",
        f"/actions/{action['id']}/transitions",
        {"action": "start", "expected_version": action["version"]},
    )
    action = w.ok(
        "post",
        f"/actions/{action['id']}/transitions",
        {
            "action": "submit",
            "expected_version": action["version"],
            "completion_note": "New latch fitted and tested.",
        },
    )
    hse.ok(
        "post",
        f"/actions/{action['id']}/transitions",
        {"action": "verify", "expected_version": action["version"]},
    )
    ins = hse.ok("get", f"/inspections/{ins['id']}")
    assert ins_step(fx, "hse_a", ins, "close").json()["status"] == "closed"


def test_failed_item_with_linked_action_cannot_be_changed_to_pass(fx):
    ins = ins_step(fx, "sup_a", scheduled(fx, template(fx)), "start").json()
    ins = answer(fx, ins, 0, "fail", "Latch is broken").json()
    fx.clients["sup_a"].ok(
        "post",
        "/actions",
        {
            "inspection_answer_id": ins["answers"][0]["id"],
            "title": "Repair the gate latch",
            "control_type": "engineering",
            "owner_id": str(fx.users["worker_a"].id),
            "due_date": today().isoformat(),
        },
        status=201,
    )
    r = answer(fx, ins, 0, "pass")
    assert r.status_code == 409 and r.json()["code"] == "finding_has_links"


def test_actions_cannot_come_from_passed_items(fx):
    ins = ins_step(fx, "sup_a", scheduled(fx, template(fx)), "start").json()
    ins = answer(fx, ins, 0, "pass").json()
    r = fx.clients["sup_a"].post(
        "/actions",
        {
            "inspection_answer_id": ins["answers"][0]["id"],
            "title": "Not a real finding",
            "control_type": "ppe",
            "owner_id": str(fx.users["worker_a"].id),
            "due_date": today().isoformat(),
        },
    )
    assert r.status_code == 409


def test_template_versions_are_immutable_snapshots(fx, db):
    tpl = template(fx)
    ins = scheduled(fx, tpl)
    assert ins["template_version"] == 1
    updated = fx.clients["hse_a"].ok(
        "post",
        f"/inspection-templates/{tpl['id']}/versions",
        {
            "change_note": "Add a lighting check",
            "items": [
                {"question": "Gate is closed and latched", "category": "Access"},
                {"question": "Gate lighting works", "category": "Lighting"},
            ],
        },
        status=201,
    )
    assert updated["published_version"] == 2
    old = fx.clients["sup_a"].ok("get", f"/inspections/{ins['id']}")
    assert old["template_version"] == 1
    assert [a["item"]["question"] for a in old["answers"]][1] == "Signage is visible from the road"
    new = scheduled(fx, tpl)
    assert new["template_version"] == 2 and len(new["answers"]) == 2
    with pytest.raises(DBAPIError, match="immutable"):
        db.execute(
            text("UPDATE template_items SET question='changed' WHERE id=:id"),
            {"id": old["answers"][0]["item"]["id"]},
        )
    db.rollback()
