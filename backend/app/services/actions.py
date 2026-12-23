"""Corrective and preventive actions with independent verification."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from sqlalchemy import Select, select

from app.core.errors import ApiError, conflict, forbidden, invalid, not_found
from app.models import CorrectiveAction, Hazard, Incident, Inspection, InspectionAnswer
from app.schemas.common import Page
from app.schemas.records import ActionCreate, ActionOut, ActionPatch, ActionTransitionIn, SourceRef
from app.services.common import (
    HSE,
    REVIEWERS,
    WORKER,
    Ctx,
    audit,
    bump,
    check_version,
    consume_quota,
    next_reference,
    notify,
    require_member,
    require_text,
    snapshot,
    users_at_site,
)
from app.services.lookup import Names
from app.services.paging import (
    ListParams,
    apply_date_range,
    apply_sort,
    apply_text_search,
    paginate,
)

NONTERMINAL = ("open", "in_progress", "submitted")
TERMINAL = ("verified", "canceled")
STATUS_GROUPS = {"open": NONTERMINAL, "terminal": TERMINAL}
ALL = (*NONTERMINAL, *TERMINAL)
HAZARD_ACTIONABLE = ("under_review", "action_required", "monitored")
INCIDENT_ACTIONABLE = ("under_review", "investigation", "action_required")
INSPECTION_ACTIONABLE = ("in_progress", "submitted", "reviewed")
PATCH_FIELDS = ("title", "description", "control_type", "priority", "owner_id", "due_date")


def visible(ctx: Ctx) -> Select[CorrectiveAction]:
    q = select(CorrectiveAction).where(
        CorrectiveAction.workspace_id == ctx.ws_id,
        CorrectiveAction.site_id.in_(list(ctx.site_ids)),
    )
    if ctx.role == WORKER:
        q = q.where(CorrectiveAction.owner_id == ctx.user.id)
    return q


def get_visible(ctx: Ctx, action_id: uuid.UUID, lock: bool = False) -> CorrectiveAction:
    q = visible(ctx).where(CorrectiveAction.id == action_id)
    if lock:
        q = q.with_for_update()
    row = ctx.db.scalar(q)
    if row is None:
        raise not_found("Action")
    return row


def is_overdue(a: CorrectiveAction, today: date) -> bool:
    return a.status in NONTERMINAL and a.due_date < today


def independence_problem(ctx: Ctx, a: CorrectiveAction) -> str | None:
    if a.owner_id == ctx.user.id:
        return "You own this action, so another HSE coordinator must verify it"
    if a.completed_by_id == ctx.user.id:
        return "You completed this action, so another HSE coordinator must verify it"
    return None


def allowed_transitions(ctx: Ctx, a: CorrectiveAction) -> list[str]:
    is_owner = a.owner_id == ctx.user.id
    out: list[str] = []
    if a.status == "open" and (is_owner or ctx.role in REVIEWERS):
        out.append("start")
    if a.status == "in_progress" and is_owner:
        out.append("submit")
    if a.status == "submitted" and ctx.role == HSE and independence_problem(ctx, a) is None:
        out += ["verify", "reject"]
    if a.status in NONTERMINAL and ctx.role in REVIEWERS:
        out.append("cancel")
    if a.status == "verified" and ctx.role == HSE:
        out.append("reopen")
    return out


def _sources(ctx: Ctx, rows: list[CorrectiveAction]) -> dict[uuid.UUID, SourceRef]:
    hz_ids = [a.hazard_id for a in rows if a.hazard_id]
    inc_ids = [a.incident_id for a in rows if a.incident_id]
    ans_ids = [a.inspection_answer_id for a in rows if a.inspection_answer_id]
    hazards = (
        {h.id: h for h in ctx.db.scalars(select(Hazard).where(Hazard.id.in_(hz_ids)))}
        if hz_ids
        else {}
    )
    incidents = (
        {i.id: i for i in ctx.db.scalars(select(Incident).where(Incident.id.in_(inc_ids)))}
        if inc_ids
        else {}
    )
    answers: dict[uuid.UUID, tuple[InspectionAnswer, Inspection]] = {}
    if ans_ids:
        for ans, ins in ctx.db.execute(
            select(InspectionAnswer, Inspection)
            .join(Inspection, Inspection.id == InspectionAnswer.inspection_id)
            .where(InspectionAnswer.id.in_(ans_ids))
        ).all():
            answers[ans.id] = (ans, ins)
    out: dict[uuid.UUID, SourceRef] = {}
    for a in rows:
        if a.hazard_id and a.hazard_id in hazards:
            h = hazards[a.hazard_id]
            out[a.id] = SourceRef(
                type="hazard", id=h.id, reference=h.reference, title=h.title, status=h.status
            )
        elif a.incident_id and a.incident_id in incidents:
            i = incidents[a.incident_id]
            out[a.id] = SourceRef(
                type="incident", id=i.id, reference=i.reference, title=i.title, status=i.status
            )
        elif a.inspection_answer_id and a.inspection_answer_id in answers:
            ans, ins = answers[a.inspection_answer_id]
            out[a.id] = SourceRef(
                type="inspection",
                id=ins.id,
                reference=ins.reference,
                title=f"Finding on {ins.area}",
                status=ins.status,
                finding_id=ans.id,
            )
    return out


def to_out(ctx: Ctx, rows: list[CorrectiveAction]) -> list[ActionOut]:
    names = Names(ctx)
    sources = _sources(ctx, rows)
    today = ctx.today
    out = []
    for a in rows:
        overdue = is_overdue(a, today)
        block = None
        if a.status == "submitted" and ctx.role == HSE:
            block = independence_problem(ctx, a)
        out.append(
            ActionOut(
                id=a.id,
                reference=a.reference,
                site=names.site(a.site_id),
                source=sources[a.id],
                title=a.title,
                description=a.description,
                control_type=a.control_type,
                priority=a.priority,
                required=a.required,
                owner=names.user(a.owner_id),
                due_date=a.due_date,
                status=a.status,
                is_overdue=overdue,
                days_overdue=(today - a.due_date).days if overdue else 0,
                completion_note=a.completion_note,
                evidence_reference=a.evidence_reference,
                completed_by=names.user_opt(a.completed_by_id),
                submitted_at=a.submitted_at,
                verifier=names.user_opt(a.verifier_id),
                verified_at=a.verified_at,
                rejection_reason=a.rejection_reason,
                cancel_reason=a.cancel_reason,
                cancel_disposition=a.cancel_disposition,
                replacement_action_id=a.replacement_action_id,
                created_by=names.user(a.created_by_id),
                version=a.version,
                created_at=a.created_at,
                updated_at=a.updated_at,
                allowed_transitions=allowed_transitions(ctx, a),
                can_edit=ctx.role in REVIEWERS and a.status in NONTERMINAL,
                verification_block_reason=block,
            )
        )
    return out


def list_actions(
    ctx: Ctx,
    p: ListParams,
    *,
    owner_id: uuid.UUID | None = None,
    mine: bool = False,
    overdue: bool = False,
    priority: str | None = None,
    source_type: str | None = None,
    hazard_id: uuid.UUID | None = None,
    incident_id: uuid.UUID | None = None,
    inspection_id: uuid.UUID | None = None,
) -> Page[ActionOut]:
    q = visible(ctx)
    if p.site_id:
        q = q.where(CorrectiveAction.site_id == p.site_id)
    statuses = p.statuses(STATUS_GROUPS, ALL)
    if statuses:
        q = q.where(CorrectiveAction.status.in_(statuses))
    if owner_id:
        q = q.where(CorrectiveAction.owner_id == owner_id)
    if mine:
        q = q.where(CorrectiveAction.owner_id == ctx.user.id)
    if overdue:
        q = q.where(CorrectiveAction.status.in_(NONTERMINAL), CorrectiveAction.due_date < ctx.today)
    if priority:
        q = q.where(CorrectiveAction.priority.in_(priority.split(",")))
    if source_type == "hazard":
        q = q.where(CorrectiveAction.hazard_id.is_not(None))
    elif source_type == "incident":
        q = q.where(CorrectiveAction.incident_id.is_not(None))
    elif source_type == "inspection":
        q = q.where(CorrectiveAction.inspection_answer_id.is_not(None))
    elif source_type:
        raise invalid("source_type", "Unknown source type")
    if hazard_id:
        q = q.where(CorrectiveAction.hazard_id == hazard_id)
    if incident_id:
        q = q.where(CorrectiveAction.incident_id == incident_id)
    if inspection_id:
        q = q.where(
            CorrectiveAction.inspection_answer_id.in_(
                select(InspectionAnswer.id).where(InspectionAnswer.inspection_id == inspection_id)
            )
        )
    q = apply_text_search(q, p.q, CorrectiveAction.reference, CorrectiveAction.title)
    q = apply_date_range(ctx, q, CorrectiveAction.created_at, p)
    q = apply_sort(
        q,
        p.sort,
        {
            "due_date": CorrectiveAction.due_date,
            "reference": CorrectiveAction.reference,
            "status": CorrectiveAction.status,
            "created_at": CorrectiveAction.created_at,
            "priority": CorrectiveAction.priority,
        },
        "due_date",
        CorrectiveAction.id,
    )
    rows, total = paginate(ctx, q, p)
    return Page(items=to_out(ctx, rows), total=total, page=p.page, page_size=p.page_size)


def _resolve_source(ctx: Ctx, data: ActionCreate) -> tuple[str, uuid.UUID, uuid.UUID, str]:
    """Return (resource_type, resource_id, site_id, reference) for a visible, open source."""
    given = [x for x in (data.hazard_id, data.incident_id, data.inspection_answer_id) if x]
    if len(given) != 1:
        raise ApiError(
            422,
            "validation_error",
            "Link the action to exactly one source",
            {"source": "Choose one hazard, incident or inspection finding"},
        )
    if data.hazard_id:
        from app.services import hazards

        h = hazards.get_visible(ctx, data.hazard_id, lock=True)
        if h.status not in HAZARD_ACTIONABLE:
            raise conflict(
                "source_not_actionable",
                f"Actions cannot be added to a {h.status.replace('_', ' ')} hazard",
            )
        return "hazard", h.id, h.site_id, h.reference
    if data.incident_id:
        from app.services import incidents

        i = incidents.get_visible(ctx, data.incident_id, lock=True)
        if i.status not in INCIDENT_ACTIONABLE:
            raise conflict(
                "source_not_actionable",
                f"Actions cannot be added to a {i.status.replace('_', ' ')} incident",
            )
        return "incident", i.id, i.site_id, i.reference
    row = ctx.db.execute(
        select(InspectionAnswer, Inspection)
        .join(Inspection, Inspection.id == InspectionAnswer.inspection_id)
        .where(
            InspectionAnswer.id == data.inspection_answer_id,
            InspectionAnswer.workspace_id == ctx.ws_id,
            Inspection.site_id.in_(list(ctx.site_ids)),
        )
    ).first()
    if row is None or ctx.role == WORKER:
        raise not_found("Inspection finding")
    ans, ins = row
    if ans.result != "fail":
        raise conflict("not_a_failure", "Actions can only be raised from failed items")
    if ins.status not in INSPECTION_ACTIONABLE:
        raise conflict("source_not_actionable", "This inspection no longer accepts actions")
    return "inspection", ins.id, ins.site_id, ins.reference


def create(ctx: Ctx, data: ActionCreate) -> CorrectiveAction:
    ctx.require_role(*REVIEWERS, message="Only supervisors and HSE coordinators assign actions")
    rtype, rid, site_id, source_ref = _resolve_source(ctx, data)
    require_member(ctx, data.owner_id, site_id, "owner_id")
    if data.due_date < ctx.today:
        raise invalid("due_date", "Due date cannot be in the past")
    consume_quota(ctx)
    a = CorrectiveAction(
        workspace_id=ctx.ws_id,
        reference=next_reference(ctx.db, ctx.ws_id, "ACT"),
        site_id=site_id,
        hazard_id=data.hazard_id,
        incident_id=data.incident_id,
        inspection_answer_id=data.inspection_answer_id,
        title=data.title,
        description=data.description,
        control_type=data.control_type,
        priority=data.priority,
        required=data.required,
        owner_id=data.owner_id,
        due_date=data.due_date,
        status="open",
        created_by_id=ctx.user.id,
        created_at=ctx.now,
        updated_at=ctx.now,
    )
    ctx.db.add(a)
    ctx.db.flush()
    audit(
        ctx,
        "action",
        a.id,
        "created",
        after={"source": source_ref, **snapshot(a, PATCH_FIELDS), "required": a.required},
    )
    audit(ctx, rtype, rid, "action_added", after={"action": a.reference, "title": a.title})
    notify(
        ctx.db,
        ctx.ws_id,
        [a.owner_id],
        type_="assignment",
        resource_type="action",
        resource_id=a.id,
        title=f"{a.reference} assigned to you: {a.title}",
        exclude=ctx.user.id,
    )
    return a


def patch(ctx: Ctx, action_id: uuid.UUID, data: ActionPatch) -> CorrectiveAction:
    a = get_visible(ctx, action_id, lock=True)
    ctx.require_role(*REVIEWERS, message="Only supervisors and HSE coordinators edit actions")
    check_version(a, data.expected_version)
    if a.status not in NONTERMINAL:
        raise conflict("invalid_state", f"A {a.status} action cannot be edited")
    changes: dict[str, Any] = {
        k: v
        for k, v in data.model_dump(exclude_unset=True, exclude={"expected_version"}).items()
        if v is not None and getattr(a, k) != v
    }
    if not changes:
        return a
    if "owner_id" in changes:
        require_member(ctx, changes["owner_id"], a.site_id, "owner_id")
    if "due_date" in changes and changes["due_date"] < ctx.today:
        raise invalid("due_date", "Due date cannot be in the past")
    before = snapshot(a, changes)
    for k, v in changes.items():
        setattr(a, k, v)
    bump(a)
    a.updated_at = ctx.now
    if "owner_id" in changes:
        audit(
            ctx,
            "action",
            a.id,
            "reassigned",
            before={"owner_id": before["owner_id"]},
            after={"owner_id": a.owner_id},
        )
        notify(
            ctx.db,
            ctx.ws_id,
            [a.owner_id],
            type_="reassignment",
            resource_type="action",
            resource_id=a.id,
            title=f"{a.reference} reassigned to you: {a.title}",
            exclude=ctx.user.id,
        )
    if "due_date" in changes:
        audit(
            ctx,
            "action",
            a.id,
            "due_date_changed",
            before={"due_date": before["due_date"]},
            after={"due_date": a.due_date},
        )
    rest = {k: v for k, v in changes.items() if k not in ("owner_id", "due_date")}
    if rest:
        audit(ctx, "action", a.id, "updated", before={k: before[k] for k in rest}, after=rest)
    return a


def _source_closed(ctx: Ctx, a: CorrectiveAction) -> bool:
    if a.hazard_id:
        return ctx.db.scalar(select(Hazard.status).where(Hazard.id == a.hazard_id)) == "closed"
    if a.incident_id:
        return (
            ctx.db.scalar(select(Incident.status).where(Incident.id == a.incident_id)) == "closed"
        )
    status = ctx.db.scalar(
        select(Inspection.status)
        .join(InspectionAnswer, InspectionAnswer.inspection_id == Inspection.id)
        .where(InspectionAnswer.id == a.inspection_answer_id)
    )
    return status == "closed"


def transition(ctx: Ctx, action_id: uuid.UUID, data: ActionTransitionIn) -> CorrectiveAction:
    a = get_visible(ctx, action_id, lock=True)
    check_version(a, data.expected_version)
    before = {"status": a.status}
    reason = data.reason.strip()
    is_owner = a.owner_id == ctx.user.id
    cmd = data.action

    def need(states: tuple[str, ...]) -> None:
        if a.status not in states:
            raise conflict(
                "invalid_transition", f"Cannot {cmd} an action that is {a.status.replace('_', ' ')}"
            )

    if cmd == "start":
        if not (is_owner or ctx.role in REVIEWERS):
            raise forbidden("Only the assignee or a reviewer can start this action")
        need(("open",))
        a.status = "in_progress"
    elif cmd == "submit":
        if not is_owner:
            raise forbidden("Only the assignee can submit completion")
        need(("in_progress",))
        a.completion_note = require_text(
            data.completion_note, "completion_note", "Completion notes", 10
        )
        a.evidence_reference = data.evidence_reference
        a.completed_by_id = ctx.user.id
        a.submitted_at = ctx.now
        a.status = "submitted"
    elif cmd in ("verify", "reject"):
        if ctx.role != HSE:
            raise forbidden("Only HSE coordinators verify corrective actions")
        need(("submitted",))
        problem = independence_problem(ctx, a)
        if problem:
            raise ApiError(403, "independent_verifier_required", problem)
        if cmd == "verify":
            a.verifier_id = ctx.user.id
            a.verified_at = ctx.now
            a.status = "verified"
        else:
            a.rejection_reason = require_text(reason, "reason", "Rejection reason", 10)
            a.status = "in_progress"
    elif cmd == "cancel":
        ctx.require_role(*REVIEWERS)
        need(NONTERMINAL)
        a.cancel_reason = require_text(reason, "reason", "Cancellation reason", 10)
        if data.replacement_action_id:
            repl = get_visible(ctx, data.replacement_action_id)
            same_source = (repl.hazard_id, repl.incident_id, repl.inspection_answer_id) == (
                a.hazard_id,
                a.incident_id,
                a.inspection_answer_id,
            )
            if repl.id == a.id or not same_source or repl.status == "canceled":
                raise invalid(
                    "replacement_action_id", "Choose an active action from the same source"
                )
            a.cancel_disposition = "replaced"
            a.replacement_action_id = repl.id
        elif ctx.role != HSE:
            raise forbidden(
                "Name a replacement action, or ask an HSE coordinator to cancel "
                "with a documented disposition"
            )
        else:
            a.cancel_disposition = "hse_disposition"
        a.status = "canceled"
    elif cmd == "reopen":
        if ctx.role != HSE:
            raise forbidden("Only HSE coordinators reopen verified actions")
        need(("verified",))
        require_text(reason, "reason", "Reopen reason", 10)
        if _source_closed(ctx, a):
            raise conflict("source_closed", "Reopen the source record first")
        a.rejection_reason = reason
        a.verifier_id = None
        a.verified_at = None
        a.status = "in_progress"

    bump(a)
    a.updated_at = ctx.now
    after: dict[str, Any] = {"status": a.status}
    if cmd == "cancel":
        after["cancel_disposition"] = a.cancel_disposition
    elif cmd == "submit":
        # Kept per submission so a returned and corrected completion stays traceable.
        after["completion_note"] = a.completion_note[:500]
        after["evidence_reference"] = a.evidence_reference
    audit(ctx, "action", a.id, cmd, before=before, after=after, reason=reason)

    if cmd == "submit":
        notify(
            ctx.db,
            ctx.ws_id,
            users_at_site(ctx.db, ctx.ws_id, a.site_id, [HSE]),
            type_="verification_requested",
            priority="normal",
            resource_type="action",
            resource_id=a.id,
            title=f"{a.reference} is ready for independent verification",
            exclude=ctx.user.id,
        )
    elif cmd == "reject":
        notify(
            ctx.db,
            ctx.ws_id,
            [a.owner_id],
            type_="rejection",
            resource_type="action",
            resource_id=a.id,
            title=f"{a.reference} verification rejected: {reason[:80]}",
            exclude=ctx.user.id,
        )
    elif cmd == "verify":
        notify(
            ctx.db,
            ctx.ws_id,
            [a.owner_id, a.created_by_id],
            type_="closure",
            resource_type="action",
            resource_id=a.id,
            title=f"{a.reference} verified by {ctx.user.display_name}",
            exclude=ctx.user.id,
        )
    elif cmd == "reopen":
        notify(
            ctx.db,
            ctx.ws_id,
            [a.owner_id],
            type_="reopening",
            resource_type="action",
            resource_id=a.id,
            title=f"{a.reference} was reopened",
            exclude=ctx.user.id,
        )
    return a
