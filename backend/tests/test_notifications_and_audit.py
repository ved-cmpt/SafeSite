"""Notification inbox, reminder job dedupe and append-only audit trail."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from app.core.timeutil import utcnow
from app.models import AuditEvent, Notification, Workspace
from app.services.jobs import run_all, run_reminders_for_workspace
from tests.fixtures import FixtureClient, build_fixture_workspace, hazard_payload, today


@pytest.fixture
def fx(app, db):
    fx = build_fixture_workspace(db)
    fx.clients = {k: FixtureClient(app, db, fx, k) for k in ("worker_a", "sup_a", "hse_a")}
    return fx


def _action(fx, due: date):
    w, sup = fx.clients["worker_a"], fx.clients["sup_a"]
    h = w.ok("post", "/hazards", hazard_payload(fx.sites["A"]), status=201)
    h = sup.ok(
        "post",
        f"/hazards/{h['id']}/transitions",
        {"action": "start_review", "expected_version": h["version"]},
    )
    return sup.ok(
        "post",
        "/actions",
        {
            "hazard_id": h["id"],
            "title": "Tape down the cable",
            "control_type": "engineering",
            "owner_id": str(fx.users["worker_a"].id),
            "due_date": due.isoformat(),
        },
        status=201,
    )


def _count(db, user_id, type_):
    return db.scalar(
        select(func.count()).where(Notification.recipient_id == user_id, Notification.type == type_)
    )


def test_reminder_job_creates_due_soon_and_overdue_once(fx, db):
    soon = _action(fx, today() + timedelta(days=2))
    late = _action(fx, today() + timedelta(days=20))
    db.execute(
        text("UPDATE corrective_actions SET due_date = CURRENT_DATE - 3 WHERE id=:id"),
        {"id": late["id"]},
    )
    db.commit()
    ws = db.get(Workspace, fx.workspace.id)
    first = run_reminders_for_workspace(db, ws, utcnow())
    db.commit()
    second = run_reminders_for_workspace(db, ws, utcnow())
    db.commit()
    assert first == 2
    assert second == 0  # dedupe keys prevent repeats
    user = fx.users["worker_a"].id
    assert _count(db, user, "due_soon") == 1
    assert _count(db, user, "overdue") == 1
    note = db.scalar(
        select(Notification).where(
            Notification.recipient_id == user, Notification.type == "overdue"
        )
    )
    assert note.dedupe_key.startswith("overdue:") and note.priority == "high"
    assert note.delivery_status == "delivered"
    assert soon["id"] != late["id"]


def test_changed_due_date_produces_a_new_reminder(fx, db):
    a = _action(fx, today() + timedelta(days=1))
    ws = db.get(Workspace, fx.workspace.id)
    run_reminders_for_workspace(db, ws, utcnow())
    db.commit()
    fx.clients["sup_a"].ok(
        "patch",
        f"/actions/{a['id']}",
        {"expected_version": a["version"], "due_date": (today() + timedelta(days=3)).isoformat()},
    )
    assert run_reminders_for_workspace(db, ws, utcnow()) == 1


def test_scheduled_runner_is_safe_to_call_repeatedly():
    first = run_all(force=True)
    assert first["status"] == "ok"
    assert run_all()["status"] == "skipped"


def test_inbox_read_and_read_all(fx):
    _action(fx, today() + timedelta(days=5))
    w = fx.clients["worker_a"]
    inbox = w.ok("get", "/notifications?unread=true")
    assert inbox["total"] >= 1
    assignment = next(n for n in inbox["items"] if n["type"] == "assignment")
    assert assignment["resource_type"] == "action"
    read = w.ok("post", f"/notifications/{assignment['id']}/read")
    assert read["read_at"] is not None
    w.ok("post", "/notifications/read-all")
    assert w.ok("get", "/notifications?unread=true")["total"] == 0
    assert w.ok("get", "/me")["unread_notifications"] == 0


def test_transitions_write_audit_events_with_request_id(fx, db):
    h = fx.clients["worker_a"].ok("post", "/hazards", hazard_payload(fx.sites["A"]), status=201)
    r = fx.clients["sup_a"].client.post(
        f"/api/v1/hazards/{h['id']}/transitions",
        json={"action": "start_review", "expected_version": h["version"]},
        headers={"x-csrf-token": fx.clients["sup_a"].csrf, "X-Request-ID": "audit-check-0001"},
    )
    assert r.status_code == 200
    event = db.scalar(
        select(AuditEvent).where(
            AuditEvent.resource_id == h["id"], AuditEvent.action == "start_review"
        )
    )
    assert event.request_id == "audit-check-0001"
    assert event.before == {"status": "submitted"} and event.after == {"status": "under_review"}
    assert event.actor_id == fx.users["sup_a"].id


def test_audit_events_are_append_only(fx, db):
    h = fx.clients["worker_a"].ok("post", "/hazards", hazard_payload(fx.sites["A"]), status=201)
    with pytest.raises(DBAPIError, match="immutable"):
        db.execute(
            text("UPDATE audit_events SET action='tampered' WHERE resource_id=:id"), {"id": h["id"]}
        )
    db.rollback()


def test_failed_transition_leaves_no_audit_event(fx, db):
    h = fx.clients["worker_a"].ok("post", "/hazards", hazard_payload(fx.sites["A"]), status=201)
    r = fx.clients["sup_a"].post(
        f"/hazards/{h['id']}/transitions", {"action": "close", "expected_version": h["version"]}
    )
    assert r.status_code in (403, 409)
    events = db.scalars(select(AuditEvent.action).where(AuditEvent.resource_id == h["id"])).all()
    assert events == ["created"]
