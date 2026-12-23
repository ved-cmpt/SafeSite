"""Seed determinism, required edge cases and reset determinism."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    CorrectiveAction,
    Hazard,
    Incident,
    Inspection,
    InspectionAnswer,
    InspectionTemplate,
    RiskAssessment,
    User,
    Workspace,
)
from app.seed.builder import seed_workspace

FIXED_NOW = datetime(2026, 6, 15, 18, 30, tzinfo=UTC)


def _workspace(db: Session, now: datetime = FIXED_NOW) -> Workspace:
    ws = Workspace(
        name="Determinism check",
        timezone="America/Edmonton",
        is_demo=True,
        records_created=0,
        created_at=now,
        updated_at=now,
        last_active_at=now,
    )
    db.add(ws)
    db.flush()
    seed_workspace(db, ws, now)
    db.commit()
    return ws


def canonical(db: Session, ws_id: Any) -> dict[str, Any]:
    """Workspace content with generated UUIDs replaced by stable keys."""
    users = {
        u.id: u.display_name for u in db.scalars(select(User).where(User.workspace_id == ws_id))
    }
    hazards = db.scalars(
        select(Hazard).where(Hazard.workspace_id == ws_id).order_by(Hazard.reference)
    ).all()
    href = {h.id: h.reference for h in hazards}
    incidents = db.scalars(
        select(Incident).where(Incident.workspace_id == ws_id).order_by(Incident.reference)
    ).all()
    iref = {i.id: i.reference for i in incidents}
    actions = db.scalars(
        select(CorrectiveAction)
        .where(CorrectiveAction.workspace_id == ws_id)
        .order_by(CorrectiveAction.reference)
    ).all()
    inspections = db.scalars(
        select(Inspection).where(Inspection.workspace_id == ws_id).order_by(Inspection.reference)
    ).all()
    risks = db.scalars(
        select(RiskAssessment)
        .where(RiskAssessment.workspace_id == ws_id)
        .order_by(RiskAssessment.created_at, RiskAssessment.likelihood)
    ).all()
    return {
        "hazards": [
            (
                h.reference,
                h.title,
                h.status,
                h.category,
                h.observed_at,
                users[h.reporter_id],
                h.version,
            )
            for h in hazards
        ],
        "incidents": [
            (i.reference, i.kind, i.status, i.occurred_at, users[i.reporter_id]) for i in incidents
        ],
        "actions": [
            (
                a.reference,
                a.title,
                a.status,
                a.due_date,
                users[a.owner_id],
                href.get(a.hazard_id) or iref.get(a.incident_id) or "finding",
                a.created_at,
                a.version,
            )
            for a in actions
        ],
        "inspections": [
            (i.reference, i.status, i.scheduled_for, i.submitted_at, i.version) for i in inspections
        ],
        "risks": [
            (
                href.get(r.hazard_id) or iref.get(r.incident_id),
                r.kind,
                r.likelihood,
                r.severity,
                r.band,
                r.review_status,
            )
            for r in risks
        ],
    }


def test_seed_is_deterministic_for_the_same_reference_time(db):
    first, second = _workspace(db), _workspace(db)
    assert canonical(db, first.id) == canonical(db, second.id)


def test_seed_counts_match_the_specification(db):
    ws = _workspace(db)

    def count(model):
        return db.scalar(select(func.count()).select_from(model).where(model.workspace_id == ws.id))

    assert count(User) == 8
    assert count(Hazard) == 24
    assert count(Incident) == 12
    # Six inspections and 30 actions from the base seed, plus the two-inspection walkthrough.
    assert count(Inspection) == 6 + 2
    assert count(CorrectiveAction) == 30 + 2
    assert count(InspectionTemplate) == 3


def test_seed_contains_required_edge_cases(db):
    ws = _workspace(db)
    hazards = db.scalars(select(Hazard).where(Hazard.workspace_id == ws.id)).all()
    assessed = set(
        db.scalars(
            select(RiskAssessment.hazard_id).where(
                RiskAssessment.workspace_id == ws.id, RiskAssessment.hazard_id.is_not(None)
            )
        )
    )
    assert any(h.status == "submitted" and h.id not in assessed for h in hazards)
    critical_waiting = db.scalars(
        select(RiskAssessment).where(
            RiskAssessment.workspace_id == ws.id,
            RiskAssessment.band == "critical",
            RiskAssessment.review_status == "proposed",
        )
    ).all()
    assert critical_waiting
    assert {h.status for h in hazards} >= {
        "draft",
        "submitted",
        "under_review",
        "action_required",
        "monitored",
        "ready_for_review",
        "closed",
        "voided",
    }
    fails = db.scalar(
        select(func.count())
        .select_from(InspectionAnswer)
        .where(InspectionAnswer.workspace_id == ws.id, InspectionAnswer.result == "fail")
    )
    assert fails >= 3
    actions = db.scalars(
        select(CorrectiveAction).where(CorrectiveAction.workspace_id == ws.id)
    ).all()
    statuses = {a.status for a in actions}
    assert statuses == {"open", "in_progress", "submitted", "verified", "canceled"}
    from app.core.timeutil import local_today

    today = local_today("America/Edmonton", FIXED_NOW)
    overdue = [a for a in actions if a.status in ("open", "in_progress") and a.due_date < today]
    assert len(overdue) >= 3
    # an action whose owner completed it, so that owner cannot verify it
    assert any(
        a.status == "submitted"
        and a.owner_id == a.completed_by_id
        and db.get(User, a.owner_id).role == "hse_coordinator"
        for a in actions
    )
    assert any(a.cancel_disposition == "replaced" and a.replacement_action_id for a in actions)
    assert {
        i.status for i in db.scalars(select(Incident).where(Incident.workspace_id == ws.id))
    } >= {"submitted", "investigation", "verification", "closed"}
    assert all(h.is_synthetic for h in hazards)


def test_seeded_closed_records_satisfy_their_own_gates(db):
    ws = _workspace(db)
    for h in db.scalars(
        select(Hazard).where(
            Hazard.workspace_id == ws.id, Hazard.status.in_(("closed", "ready_for_review"))
        )
    ):
        open_actions = db.scalar(
            select(func.count()).where(
                CorrectiveAction.hazard_id == h.id,
                CorrectiveAction.status.not_in(("verified", "canceled")),
            )
        )
        assert open_actions == 0, h.reference


def test_reset_produces_the_same_content_shape(visitor, db):
    before = canonical(db, visitor.me["workspace"]["id"])
    me = visitor.ok("post", "/demo/reset", {"confirm": True})
    after = canonical(db, me["workspace"]["id"])
    strip = lambda rows: [tuple(x for x in r if not isinstance(x, datetime)) for r in rows]
    for key in before:
        assert strip(before[key]) == strip(after[key]), key
