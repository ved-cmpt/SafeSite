"""One timeline per inspection: failed item -> finding -> action -> evidence -> verification.

Everything comes from records and the append-only audit trail, so a returned submission, its
reason and the corrected evidence all stay visible after the action is verified.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select

from app.models import AuditEvent, CorrectiveAction, InspectionAnswer, TemplateItem, TemplateVersion
from app.schemas.trail import TrailAction, TrailEvent, TrailItem, TrailOut
from app.services import actions as actions_svc
from app.services import inspections as inspections_svc
from app.services.common import Ctx
from app.services.lookup import Names

# Audit actions shown on the trail, in plain words.
ACTION_EVENTS = {
    "created": "Action assigned",
    "start": "Work started",
    "submit": "Completion submitted",
    "reject": "Returned by verifier",
    "verify": "Independently verified",
    "cancel": "Action cancelled",
    "reopen": "Reopened",
    "reassigned": "Reassigned",
    "due_date_changed": "Due date changed",
}
INSPECTION_EVENTS = {
    "submit": "Inspection submitted",
    "review": "Inspection reviewed",
    "close": "Inspection closed",
    "reopen": "Inspection reopened",
}


def _text(values: dict[str, Any] | None, key: str) -> str:
    value = (values or {}).get(key)
    return value if isinstance(value, str) else ""


def _event(names: Names, e: AuditEvent, label: str) -> TrailEvent:
    after = e.after or {}
    return TrailEvent(
        at=e.created_at,
        kind=e.action,
        label=label,
        actor=names.user_opt(e.actor_id),
        status=_text(after, "status") or None,
        reason=e.reason or None,
        completion_note=_text(after, "completion_note") or None,
        evidence_reference=_text(after, "evidence_reference") or None,
    )


def build(ctx: Ctx, inspection_id: uuid.UUID) -> TrailOut:
    ins = inspections_svc.get_visible(ctx, inspection_id)
    names = Names(ctx)
    version = ctx.db.get(TemplateVersion, ins.template_version_id)
    answers = list(
        ctx.db.scalars(
            select(InspectionAnswer).where(
                InspectionAnswer.workspace_id == ctx.ws_id,
                InspectionAnswer.inspection_id == ins.id,
                InspectionAnswer.result == "fail",
            )
        )
    )
    items = {
        i.id: i
        for i in ctx.db.scalars(
            select(TemplateItem).where(TemplateItem.id.in_([a.item_id for a in answers]))
        )
    }
    answers.sort(key=lambda a: items[a.item_id].position)
    # Actions this persona may open; others still count but are listed without a link.
    visible_ids = set(
        ctx.db.scalars(
            actions_svc.visible(ctx)
            .with_only_columns(CorrectiveAction.id)
            .where(CorrectiveAction.inspection_answer_id.in_([a.id for a in answers]))
        )
    )
    actions = list(
        ctx.db.scalars(
            select(CorrectiveAction)
            .where(
                CorrectiveAction.workspace_id == ctx.ws_id,
                CorrectiveAction.inspection_answer_id.in_([a.id for a in answers]),
            )
            .order_by(CorrectiveAction.reference)
        )
    )
    resource_ids = [ins.id, *[a.id for a in actions]]
    events: dict[uuid.UUID, list[AuditEvent]] = {rid: [] for rid in resource_ids}
    for e in ctx.db.scalars(
        select(AuditEvent)
        .where(AuditEvent.workspace_id == ctx.ws_id, AuditEvent.resource_id.in_(resource_ids))
        .order_by(AuditEvent.created_at, AuditEvent.id)
    ):
        events[e.resource_id].append(e)

    by_answer: dict[uuid.UUID, list[CorrectiveAction]] = {}
    for a in actions:
        assert a.inspection_answer_id is not None
        by_answer.setdefault(a.inspection_answer_id, []).append(a)

    out_items: list[TrailItem] = []
    for ans in answers:
        item = items[ans.item_id]
        trail_actions = []
        for a in by_answer.get(ans.id, []):
            evs = [
                _event(names, e, ACTION_EVENTS[e.action])
                for e in events[a.id]
                if e.action in ACTION_EVENTS
            ]
            trail_actions.append(
                TrailAction(
                    id=a.id,
                    reference=a.reference,
                    title=a.title,
                    status=a.status,
                    owner=names.user(a.owner_id),
                    due_date=a.due_date,
                    is_overdue=actions_svc.is_overdue(a, ctx.today),
                    evidence_reference=a.evidence_reference or None,
                    completed_by=names.user_opt(a.completed_by_id),
                    verifier=names.user_opt(a.verifier_id),
                    verified_at=a.verified_at,
                    returned_count=sum(1 for e in evs if e.kind == "reject"),
                    can_open=a.id in visible_ids,
                    events=evs,
                )
            )
        resolved = bool(trail_actions) and all(
            t.status in ("verified", "canceled") for t in trail_actions
        )
        out_items.append(
            TrailItem(
                answer_id=ans.id,
                position=item.position,
                question=item.question,
                category=item.category,
                observation=ans.notes,
                answered_by=names.user(ans.answered_by_id),
                answered_at=ans.answered_at,
                disposition_note=ans.disposition_note or None,
                disposition_by=names.user_opt(ans.disposition_by_id),
                linked_hazard_id=ans.linked_hazard_id,
                actions=trail_actions,
                state=(
                    "verified"
                    if resolved and any(t.status == "verified" for t in trail_actions)
                    else "disposed"
                    if ans.disposition_note and not trail_actions
                    else "open"
                ),
            )
        )

    inspection_events = [
        _event(names, e, INSPECTION_EVENTS[e.action])
        for e in events[ins.id]
        if e.action in INSPECTION_EVENTS
    ]
    return TrailOut(
        inspection_id=ins.id,
        reference=ins.reference,
        status=ins.status,
        site=names.site(ins.site_id),
        area=ins.area,
        template=version.title if version else "",
        template_version=version.version if version else 0,
        inspector=names.user(ins.inspector_id),
        items=out_items,
        inspection_events=inspection_events,
        generated_at=ctx.now,
    )
