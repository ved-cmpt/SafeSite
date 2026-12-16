"""Hazard lifecycle, corrective actions, independent verification and concurrency."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.core.timeutil import local_today, utcnow
from app.models import AuditEvent, CorrectiveAction, Notification
from app.services.actions import is_overdue
from tests.fixtures import FixtureClient, build_fixture_workspace, hazard_payload, today


@pytest.fixture
def fx(app, db):
    fx = build_fixture_workspace(db)
    fx.clients = {k: FixtureClient(app, db, fx, k) for k in fx.users}
    return fx


def triaged(fx, band=(2, 3)):
    """A hazard reported by worker_a, reviewed and rated by sup_a, in action_required."""
    w, sup = fx.clients["worker_a"], fx.clients["sup_a"]
    h = w.ok("post", "/hazards", hazard_payload(fx.sites["A"]), status=201)
    h = sup.ok(
        "post",
        f"/hazards/{h['id']}/transitions",
        {"action": "start_review", "expected_version": h["version"]},
    )
    sup.ok(
        "post",
        f"/hazards/{h['id']}/assessments",
        {
            "likelihood": band[0],
            "severity": band[1],
            "rationale": "Rated during triage",
            "control_type": "engineering",
        },
        status=201,
    )
    h = sup.ok("get", f"/hazards/{h['id']}")
    return sup.ok(
        "post",
        f"/hazards/{h['id']}/transitions",
        {"action": "require_action", "expected_version": h["version"]},
    )


def new_action(fx, h, owner="worker_a", by="sup_a", **extra):
    body = {
        "hazard_id": h["id"],
        "title": "Fix the loose cable",
        "control_type": "engineering",
        "owner_id": str(fx.users[owner].id),
        "due_date": (today() + timedelta(days=5)).isoformat(),
        **extra,
    }
    return fx.clients[by].ok("post", "/actions", body, status=201)


def act(fx, who, a, action, **extra):
    return fx.clients[who].post(
        f"/actions/{a['id']}/transitions",
        {"action": action, "expected_version": a["version"], **extra},
    )


def complete(fx, a, owner="worker_a"):
    a = act(fx, owner, a, "start").json()
    r = act(fx, owner, a, "submit", completion_note="Cable re-routed and clipped to the wall.")
    assert r.status_code == 200, r.text
    return r.json()


# ------------------------------------------------------------------ hazards


def test_submission_requires_meaningful_text_but_drafts_do_not(fx):
    w = fx.clients["worker_a"]
    r = w.post("/hazards", hazard_payload(fx.sites["A"], description="Too short"))
    assert r.status_code == 422
    assert "description" in r.json()["field_errors"]
    draft = w.ok(
        "post",
        "/hazards",
        hazard_payload(fx.sites["A"], description="Short", submit=False),
        status=201,
    )
    assert draft["status"] == "draft"
    assert fx.clients["sup_a"].get(f"/hazards/{draft['id']}").status_code == 404
    r = w.post(
        f"/hazards/{draft['id']}/transitions",
        {"action": "submit", "expected_version": draft["version"]},
    )
    assert r.status_code == 422
    draft = w.ok(
        "patch",
        f"/hazards/{draft['id']}",
        {
            "expected_version": draft["version"],
            "description": "Cable lying across the walkway at the gate.",
        },
    )
    sub = w.ok(
        "post",
        f"/hazards/{draft['id']}/transitions",
        {"action": "submit", "expected_version": draft["version"]},
    )
    assert sub["status"] == "submitted"


def test_future_observation_time_is_rejected(fx):
    future = (utcnow() + timedelta(hours=2)).isoformat()
    r = fx.clients["worker_a"].post("/hazards", hazard_payload(fx.sites["A"], observed_at=future))
    assert r.status_code == 422


def test_references_are_sequential_per_workspace(fx):
    w = fx.clients["worker_a"]
    refs = [
        w.ok("post", "/hazards", hazard_payload(fx.sites["A"]), status=201)["reference"]
        for _ in range(3)
    ]
    assert refs == ["HAZ-0001", "HAZ-0002", "HAZ-0003"]


def test_reporter_cannot_edit_after_submission_and_amendments_are_audited(fx, db):
    w, sup = fx.clients["worker_a"], fx.clients["sup_a"]
    h = w.ok("post", "/hazards", hazard_payload(fx.sites["A"]), status=201)
    assert (
        w.patch(f"/hazards/{h['id']}", {"expected_version": 1, "title": "Changed"}).status_code
        == 403
    )
    r = sup.patch(
        f"/hazards/{h['id']}", {"expected_version": 1, "observed_at": utcnow().isoformat()}
    )
    assert r.status_code == 422
    amended = sup.ok(
        "patch",
        f"/hazards/{h['id']}",
        {"expected_version": 1, "title": "Loose cable across gate walkway"},
    )
    assert amended["version"] == 2
    event = db.scalar(
        select(AuditEvent).where(AuditEvent.resource_id == h["id"], AuditEvent.action == "amended")
    )
    assert event.before == {"title": "Trip hazard at the gate"}
    assert event.after == {"title": "Loose cable across gate walkway"}


def test_void_requires_reason_and_reopen_restores_review(fx):
    sup, hse = fx.clients["sup_a"], fx.clients["hse_a"]
    h = fx.clients["worker_a"].ok("post", "/hazards", hazard_payload(fx.sites["A"]), status=201)
    r = sup.post(
        f"/hazards/{h['id']}/transitions", {"action": "void", "expected_version": h["version"]}
    )
    assert r.status_code == 422
    v = sup.ok(
        "post",
        f"/hazards/{h['id']}/transitions",
        {
            "action": "void",
            "expected_version": h["version"],
            "reason": "Duplicate of an existing report",
        },
    )
    assert v["status"] == "voided" and v["status_reason"].startswith("Duplicate")
    assert (
        sup.post(
            f"/hazards/{h['id']}/transitions",
            {
                "action": "reopen",
                "expected_version": v["version"],
                "reason": "Not a duplicate after all",
            },
        ).status_code
        == 403
    )
    reopened = hse.ok(
        "post",
        f"/hazards/{h['id']}/transitions",
        {
            "action": "reopen",
            "expected_version": v["version"],
            "reason": "Not a duplicate after all",
        },
    )
    assert reopened["status"] == "under_review"


def test_full_hazard_to_closure_flow_with_gates(fx, db):
    h = triaged(fx)
    sup, hse = fx.clients["sup_a"], fx.clients["hse_a"]
    r = sup.post(
        f"/hazards/{h['id']}/transitions",
        {"action": "request_closure", "expected_version": h["version"]},
    )
    assert r.status_code == 409 and r.json()["code"] == "actions_required"

    a = new_action(fx, h)
    r = sup.post(
        f"/hazards/{h['id']}/transitions",
        {"action": "request_closure", "expected_version": h["version"]},
    )
    assert r.status_code == 409 and r.json()["code"] == "actions_unresolved"

    a = complete(fx, a)
    assert a["status"] == "submitted"
    assert "verify" not in a["allowed_transitions"]
    verified = act(fx, "hse_a", a, "verify")
    assert verified.status_code == 200, verified.text
    assert verified.json()["verifier"]["name"] == "Hse A"

    h = sup.ok("get", f"/hazards/{h['id']}")
    h = sup.ok(
        "post",
        f"/hazards/{h['id']}/transitions",
        {"action": "request_closure", "expected_version": h["version"]},
    )
    assert h["status"] == "ready_for_review"
    r = sup.post(
        f"/hazards/{h['id']}/transitions", {"action": "close", "expected_version": h["version"]}
    )
    assert r.status_code == 403
    closed = hse.ok(
        "post",
        f"/hazards/{h['id']}/transitions",
        {
            "action": "close",
            "expected_version": h["version"],
            "reason": "Cable removed and verified",
        },
    )
    assert closed["status"] == "closed"
    actions = [
        e.action
        for e in db.scalars(
            select(AuditEvent)
            .where(AuditEvent.resource_id == h["id"])
            .order_by(AuditEvent.created_at)
        )
    ]
    assert actions[:2] == ["created", "start_review"]
    assert actions[-1] == "close"
    closure_note = db.scalar(
        select(Notification).where(
            Notification.recipient_id == fx.users["worker_a"].id,
            Notification.type == "closure",
            Notification.resource_id == h["id"],
        )
    )
    assert closure_note is not None


# ------------------------------------------------------------------ actions


def test_action_owner_must_belong_to_site_and_due_date_not_past(fx):
    h = triaged(fx)
    sup = fx.clients["sup_a"]
    body = {
        "hazard_id": h["id"],
        "title": "Fix the loose cable",
        "control_type": "engineering",
        "owner_id": str(fx.users["worker_b"].id),
        "due_date": (today() + timedelta(days=5)).isoformat(),
    }
    r = sup.post("/actions", body)
    assert r.status_code == 422 and "owner_id" in r.json()["field_errors"]
    body["owner_id"] = str(fx.users["worker_a"].id)
    body["due_date"] = (today() - timedelta(days=5)).isoformat()
    assert sup.post("/actions", body).status_code == 422


def test_action_needs_exactly_one_source(fx):
    h = triaged(fx)
    body = {
        "hazard_id": h["id"],
        "incident_id": h["id"],
        "title": "Two sources at once",
        "control_type": "ppe",
        "owner_id": str(fx.users["worker_a"].id),
        "due_date": today().isoformat(),
    }
    r = fx.clients["sup_a"].post("/actions", body)
    assert r.status_code == 422


def test_database_enforces_exactly_one_source(fx, db):
    h = triaged(fx)
    a = new_action(fx, h)
    with pytest.raises(IntegrityError):
        db.execute(
            text("UPDATE corrective_actions SET hazard_id = NULL WHERE id = :id"), {"id": a["id"]}
        )
    db.rollback()


def test_only_owner_submits_completion(fx):
    a = new_action(fx, triaged(fx))
    a = act(fx, "sup_a", a, "start").json()
    r = act(fx, "sup_a", a, "submit", completion_note="Supervisor trying to complete it")
    assert r.status_code == 403
    r = act(fx, "worker_a", a, "submit", completion_note="short")
    assert r.status_code == 422


def test_supervisor_cannot_verify(fx):
    a = complete(fx, new_action(fx, triaged(fx)))
    r = act(fx, "sup_a", a, "verify")
    assert r.status_code == 403


def test_hse_cannot_verify_action_they_completed(fx):
    h = triaged(fx)
    a = new_action(fx, h, owner="hse_a")
    a = complete(fx, a, owner="hse_a")
    r = act(fx, "hse_a", a, "verify")
    assert r.status_code == 403
    assert r.json()["code"] == "independent_verifier_required"
    view = fx.clients["hse_a"].ok("get", f"/actions/{a['id']}")
    assert view["verification_block_reason"]
    assert act(fx, "hse_ab", a, "verify").status_code == 200


def test_database_rejects_self_verification(fx, db):
    a = complete(fx, new_action(fx, triaged(fx)))
    with pytest.raises(IntegrityError):
        db.execute(
            text(
                "UPDATE corrective_actions SET status='verified', verifier_id=owner_id, "
                "verified_at=now() WHERE id=:id"
            ),
            {"id": a["id"]},
        )
    db.rollback()


def test_rejection_returns_to_in_progress_with_reason_and_notifies_owner(fx, db):
    a = complete(fx, new_action(fx, triaged(fx)))
    assert act(fx, "hse_a", a, "reject").status_code == 422
    r = act(fx, "hse_a", a, "reject", reason="Cable clips are missing on the second run")
    assert r.status_code == 200
    assert r.json()["status"] == "in_progress"
    assert r.json()["rejection_reason"].startswith("Cable clips")
    note = db.scalar(
        select(Notification).where(
            Notification.recipient_id == fx.users["worker_a"].id, Notification.type == "rejection"
        )
    )
    assert note is not None


def test_cancel_rules_for_required_actions(fx):
    h = triaged(fx)
    a = new_action(fx, h)
    r = act(fx, "sup_a", a, "cancel", reason="Not needed after all")
    assert r.status_code == 403  # supervisor must name a replacement
    other = new_action(fx, triaged(fx))
    r = act(
        fx,
        "sup_a",
        a,
        "cancel",
        reason="Replaced by a better fix",
        replacement_action_id=other["id"],
    )
    assert r.status_code == 422  # replacement must share the source
    replacement = new_action(fx, h)
    r = act(
        fx,
        "sup_a",
        a,
        "cancel",
        reason="Replaced by a better fix",
        replacement_action_id=replacement["id"],
    )
    assert r.status_code == 200
    assert r.json()["cancel_disposition"] == "replaced"
    r = act(fx, "hse_a", replacement, "cancel", reason="Hazard removed at source by client")
    assert r.status_code == 200
    assert r.json()["cancel_disposition"] == "hse_disposition"


def test_stale_version_returns_conflict(fx):
    a = new_action(fx, triaged(fx))
    assert act(fx, "worker_a", a, "start").status_code == 200
    r = act(fx, "sup_a", a, "start")  # same expected_version as before
    assert r.status_code == 409
    assert r.json()["code"] == "version_conflict"
    r = fx.clients["sup_a"].patch(
        f"/actions/{a['id']}", {"expected_version": a["version"], "priority": "high"}
    )
    assert r.status_code == 409


def test_reassignment_and_due_date_history(fx, db):
    a = new_action(fx, triaged(fx))
    new_due = (today() + timedelta(days=9)).isoformat()
    updated = fx.clients["sup_a"].ok(
        "patch",
        f"/actions/{a['id']}",
        {
            "expected_version": a["version"],
            "owner_id": str(fx.users["worker_a2"].id),
            "due_date": new_due,
        },
    )
    assert updated["owner"]["name"] == "Worker A2"
    actions = {
        e.action for e in db.scalars(select(AuditEvent).where(AuditEvent.resource_id == a["id"]))
    }
    assert {"reassigned", "due_date_changed"} <= actions
    note = db.scalar(
        select(Notification).where(
            Notification.recipient_id == fx.users["worker_a2"].id,
            Notification.type == "reassignment",
        )
    )
    assert note is not None


def test_worker_sees_only_assigned_actions(fx):
    a = new_action(fx, triaged(fx))
    assert fx.clients["worker_a"].ok("get", "/actions")["total"] == 1
    assert fx.clients["worker_a2"].get(f"/actions/{a['id']}").status_code == 404


def test_overdue_uses_workspace_local_date():
    a = CorrectiveAction(status="open", due_date=date(2026, 3, 9))
    # 05:30 UTC on March 10 is still March 9 in Edmonton (UTC-6 in early March).
    moment = datetime(2026, 3, 10, 5, 30, tzinfo=UTC)
    local = local_today("America/Edmonton", moment)
    assert local == date(2026, 3, 9)
    assert is_overdue(a, local) is False
    assert is_overdue(a, local_today("UTC", moment)) is True
    a.status = "verified"
    assert is_overdue(a, date(2030, 1, 1)) is False


def test_overdue_filter_matches_definition(fx, db):
    a = new_action(fx, triaged(fx))
    db.execute(
        text("UPDATE corrective_actions SET due_date = due_date - 10 WHERE id=:id"), {"id": a["id"]}
    )
    db.commit()
    page = fx.clients["sup_a"].ok("get", "/actions?overdue=true")
    assert [x["id"] for x in page["items"]] == [a["id"]]
    assert page["items"][0]["is_overdue"] is True
    assert page["items"][0]["days_overdue"] >= 4
