"""Incidents and near misses: reporting, investigation and verified closure."""

from __future__ import annotations

import uuid

from sqlalchemy import Select, select

from app.core.errors import ApiError, conflict, forbidden, invalid, not_found
from app.models import Incident, Site
from app.schemas.common import Page, TransitionIn
from app.schemas.records import IncidentCreate, IncidentOut, IncidentPatch
from app.services import risk
from app.services.common import (
    HSE,
    REVIEWERS,
    SUPERVISOR,
    WORKER,
    Ctx,
    audit,
    bump,
    check_version,
    consume_quota,
    next_reference,
    notify,
    require_text,
    snapshot,
    users_at_site,
)
from app.services.gates import action_gate, require_actions_resolved
from app.services.lookup import Names, latest_band_subquery, latest_risks, open_action_counts
from app.services.paging import (
    ListParams,
    apply_date_range,
    apply_sort,
    apply_text_search,
    paginate,
)

OPEN_STATES = ("submitted", "under_review", "investigation", "action_required", "verification")
TERMINAL = ("closed", "voided")
STATUS_GROUPS = {
    "open": OPEN_STATES,
    "terminal": TERMINAL,
    # The dashboard scope (drafts excluded), so a chart segment opens the records it counted.
    "reported": (*OPEN_STATES, *TERMINAL),
}
ALL_STATUSES = ("draft", *OPEN_STATES, *TERMINAL)
REPORT_FIELDS = (
    "site_id",
    "kind",
    "title",
    "location",
    "occurred_at",
    "summary",
    "immediate_response",
    "potential_consequence",
    "contributing_factors",
)
REVIEW_EDITABLE = ("kind", "title", "location", "contributing_factors", "investigation_summary")
ASSESSABLE = OPEN_STATES

TRANSITIONS: dict[str, tuple[tuple[str, ...], str, tuple[str, ...]]] = {
    "submit": (("draft",), "submitted", (WORKER, SUPERVISOR, HSE)),
    "start_review": (("submitted",), "under_review", REVIEWERS),
    "start_investigation": (("under_review",), "investigation", REVIEWERS),
    "require_action": (("investigation",), "action_required", REVIEWERS),
    "mark_no_action_required": (("investigation",), "verification", (HSE,)),
    "request_verification": (("action_required",), "verification", REVIEWERS),
    "close": (("verification",), "closed", (HSE,)),
    "void": (("submitted", "under_review"), "voided", REVIEWERS),
    "reopen": (("closed",), "investigation", (HSE,)),
}


def visible(ctx: Ctx) -> Select[Incident]:
    q = select(Incident).where(
        Incident.workspace_id == ctx.ws_id, Incident.site_id.in_(list(ctx.site_ids))
    )
    q = q.where((Incident.status != "draft") | (Incident.reporter_id == ctx.user.id))
    if ctx.role == WORKER:
        q = q.where(Incident.reporter_id == ctx.user.id)
    return q


def get_visible(ctx: Ctx, incident_id: uuid.UUID, lock: bool = False) -> Incident:
    q = visible(ctx).where(Incident.id == incident_id)
    if lock:
        q = q.with_for_update()
    row = ctx.db.scalar(q)
    if row is None:
        raise not_found("Incident")
    return row


def allowed_transitions(ctx: Ctx, i: Incident) -> list[str]:
    out = []
    for name, (sources, _t, roles) in TRANSITIONS.items():
        if i.status in sources and ctx.role in roles:
            if name == "submit" and i.reporter_id != ctx.user.id:
                continue
            out.append(name)
    return out


def to_out(ctx: Ctx, rows: list[Incident]) -> list[IncidentOut]:
    names = Names(ctx)
    ids = [i.id for i in rows]
    risks = latest_risks(ctx, ids, "incident_id")
    counts = open_action_counts(ctx, ids, "incident_id")
    reviewer = ctx.role in REVIEWERS
    return [
        IncidentOut(
            id=i.id,
            reference=i.reference,
            site=names.site(i.site_id),
            reporter=names.user(i.reporter_id),
            kind=i.kind,
            title=i.title,
            location=i.location,
            occurred_at=i.occurred_at,
            reported_at=i.reported_at,
            summary=i.summary,
            immediate_response=i.immediate_response,
            potential_consequence=i.potential_consequence,
            contributing_factors=i.contributing_factors,
            investigation_summary=i.investigation_summary,
            no_action_rationale=i.no_action_rationale,
            status=i.status,
            status_reason=i.status_reason,
            closed_at=i.closed_at,
            submitted_at=i.submitted_at,
            risk=risks.get(i.id),
            open_actions=counts.get(i.id, 0),
            version=i.version,
            created_at=i.created_at,
            updated_at=i.updated_at,
            allowed_transitions=allowed_transitions(ctx, i),
            can_edit=(i.status == "draft" and i.reporter_id == ctx.user.id)
            or (reviewer and i.status in OPEN_STATES),
            can_assess=reviewer and i.status in ASSESSABLE,
            can_add_action=reviewer
            and i.status in ("under_review", "investigation", "action_required"),
            can_edit_investigation=reviewer
            and i.status in ("under_review", "investigation", "action_required"),
        )
        for i in rows
    ]


def list_incidents(
    ctx: Ctx,
    p: ListParams,
    *,
    kind: str | None = None,
    risk_band: str | None = None,
    mine: bool = False,
    date_basis: str = "occurred",
) -> Page[IncidentOut]:
    q = visible(ctx)
    if p.site_id:
        q = q.where(Incident.site_id == p.site_id)
    statuses = p.statuses(STATUS_GROUPS, ALL_STATUSES)
    if statuses:
        q = q.where(Incident.status.in_(statuses))
    if kind:
        q = q.where(Incident.kind.in_(kind.split(",")))
    if risk_band:
        band = latest_band_subquery("incident_id")
        bands = risk_band.split(",")
        cond = band.in_([b for b in bands if b != "unassessed"])
        if "unassessed" in bands:
            cond = cond | band.is_(None)
        q = q.where(cond)
    if mine:
        q = q.where(Incident.reporter_id == ctx.user.id)
    q = apply_text_search(q, p.q, Incident.reference, Incident.title, Incident.location)
    # The occurrence date is the default basis (as on the overview); the report date is separate.
    date_col = Incident.reported_at if date_basis == "reported" else Incident.occurred_at
    q = apply_date_range(ctx, q, date_col, p)
    q = apply_sort(
        q,
        p.sort,
        {
            "occurred_at": Incident.occurred_at,
            "reported_at": Incident.reported_at,
            "reference": Incident.reference,
            "status": Incident.status,
            "kind": Incident.kind,
        },
        "-occurred_at",
        Incident.id,
    )
    rows, total = paginate(ctx, q, p)
    return Page(items=to_out(ctx, rows), total=total, page=p.page, page_size=p.page_size)


def _active_site(ctx: Ctx, site_id: uuid.UUID) -> Site:
    site = ctx.db.scalar(select(Site).where(Site.id == site_id, Site.workspace_id == ctx.ws_id))
    if site is None or site.id not in ctx.site_ids:
        raise invalid("site_id", "Choose a site you are assigned to")
    if site.status != "active":
        raise invalid("site_id", "This site is archived and does not accept new records")
    return site


def _validate_submission(i: Incident) -> None:
    require_text(i.title, "title", "Title", 5)
    require_text(i.summary, "summary", "What happened", 15)


def create(ctx: Ctx, data: IncidentCreate) -> Incident:
    if ctx.role not in (WORKER, SUPERVISOR, HSE):
        raise forbidden("This role cannot report incidents")
    _active_site(ctx, data.site_id)
    if data.occurred_at > ctx.now:
        raise invalid("occurred_at", "Occurrence time cannot be in the future")
    consume_quota(ctx)
    i = Incident(
        workspace_id=ctx.ws_id,
        reference=next_reference(ctx.db, ctx.ws_id, "INC"),
        reporter_id=ctx.user.id,
        reported_at=ctx.now,
        status="draft",
        is_synthetic=True,
        created_at=ctx.now,
        updated_at=ctx.now,
        **data.model_dump(include=set(REPORT_FIELDS)),
    )
    if data.submit:
        _validate_submission(i)
        i.status = "submitted"
        i.submitted_at = ctx.now
    else:
        require_text(i.title, "title", "Title", 3)
    ctx.db.add(i)
    ctx.db.flush()
    audit(
        ctx, "incident", i.id, "created", after={"status": i.status, **snapshot(i, REPORT_FIELDS)}
    )
    if i.status == "submitted":
        _notify_new(ctx, i)
    return i


def _notify_new(ctx: Ctx, i: Incident) -> None:
    label = "Near miss" if i.kind == "near_miss" else "Incident"
    notify(
        ctx.db,
        ctx.ws_id,
        users_at_site(ctx.db, ctx.ws_id, i.site_id, [SUPERVISOR, HSE]),
        type_="new_report",
        priority="high" if i.kind == "injury_illness" else "normal",
        resource_type="incident",
        resource_id=i.id,
        title=f"{label} {i.reference}: {i.title}",
        exclude=ctx.user.id,
    )


def patch(ctx: Ctx, incident_id: uuid.UUID, data: IncidentPatch) -> Incident:
    i = get_visible(ctx, incident_id, lock=True)
    check_version(i, data.expected_version)
    changes = data.model_dump(exclude_unset=True, exclude={"expected_version"})
    if i.status == "draft":
        if i.reporter_id != ctx.user.id:
            raise forbidden("Only the reporter can edit a draft")
        if "investigation_summary" in changes:
            raise invalid("investigation_summary", "Investigation notes come after submission")
    elif i.status in OPEN_STATES and ctx.role in REVIEWERS:
        blocked = set(changes) - set(REVIEW_EDITABLE)
        if blocked:
            # The original submission is retained; reviewers add investigation notes instead.
            raise ApiError(
                422,
                "validation_error",
                "The original report cannot be changed",
                dict.fromkeys(blocked, "Locked after submission"),
            )
    else:
        raise forbidden("This incident can no longer be edited")
    if changes.get("site_id"):
        _active_site(ctx, changes["site_id"])
    if changes.get("occurred_at") and changes["occurred_at"] > ctx.now:
        raise invalid("occurred_at", "Occurrence time cannot be in the future")
    changes = {k: v for k, v in changes.items() if v is not None and getattr(i, k) != v}
    if not changes:
        return i
    before = snapshot(i, changes)
    for k, v in changes.items():
        setattr(i, k, v)
    if "occurred_at" in changes and i.reported_at < i.occurred_at:
        i.reported_at = i.occurred_at
    bump(i)
    i.updated_at = ctx.now
    action = (
        "investigation_updated"
        if set(changes) == {"investigation_summary"}
        else ("draft_edited" if i.status == "draft" else "amended")
    )
    audit(ctx, "incident", i.id, action, before=before, after=changes)
    return i


def _closure_gate(ctx: Ctx, i: Incident) -> None:
    if not i.no_action_rationale:
        gate = action_gate(ctx.db, ctx.ws_id, incident_id=i.id)
        require_actions_resolved(gate, need_at_least_one=True)
    else:
        gate = action_gate(ctx.db, ctx.ws_id, incident_id=i.id)
        require_actions_resolved(gate, need_at_least_one=False)
    if risk.needs_hse_review(risk.latest(ctx, incident_id=i.id)):
        raise conflict("hse_review_required", "The latest risk rating needs HSE review")


def transition(ctx: Ctx, incident_id: uuid.UUID, data: TransitionIn) -> Incident:
    spec = TRANSITIONS.get(data.action)
    if spec is None:
        raise invalid("action", "Unknown action")
    sources, target, roles = spec
    i = get_visible(ctx, incident_id, lock=True)
    check_version(i, data.expected_version)
    if ctx.role not in roles:
        raise forbidden()
    if i.status not in sources:
        raise conflict(
            "invalid_transition",
            f"Cannot {data.action.replace('_', ' ')} an "
            f"incident that is {i.status.replace('_', ' ')}",
        )
    reason = data.reason.strip()
    before = i.status

    if data.action == "submit":
        if i.reporter_id != ctx.user.id:
            raise forbidden("Only the reporter can submit this draft")
        _validate_submission(i)
        i.submitted_at = ctx.now
        i.reported_at = max(ctx.now, i.occurred_at)
    elif data.action == "require_action":
        require_text(i.investigation_summary, "investigation_summary", "Investigation summary", 20)
    elif data.action == "mark_no_action_required":
        require_text(i.investigation_summary, "investigation_summary", "Investigation summary", 20)
        i.no_action_rationale = require_text(reason, "reason", "No-action rationale", 20)
    elif data.action == "request_verification":
        gate = action_gate(ctx.db, ctx.ws_id, incident_id=i.id)
        require_actions_resolved(gate, need_at_least_one=True)
    elif data.action == "close":
        _closure_gate(ctx, i)
        i.closed_by_id = ctx.user.id
        i.closed_at = ctx.now
        i.status_reason = reason
    elif data.action == "void":
        i.status_reason = require_text(reason, "reason", "Void reason", 10)
    elif data.action == "reopen":
        i.status_reason = require_text(reason, "reason", "Reopen reason", 10)
        i.no_action_rationale = ""
        i.closed_at = None
        i.closed_by_id = None

    i.status = target
    bump(i)
    i.updated_at = ctx.now
    audit(
        ctx,
        "incident",
        i.id,
        data.action,
        before={"status": before},
        after={"status": target},
        reason=reason,
    )
    if data.action == "submit":
        _notify_new(ctx, i)
    elif data.action == "close":
        notify(
            ctx.db,
            ctx.ws_id,
            [i.reporter_id],
            type_="closure",
            resource_type="incident",
            resource_id=i.id,
            title=f"{i.reference} was closed",
            exclude=ctx.user.id,
        )
    elif data.action == "reopen":
        notify(
            ctx.db,
            ctx.ws_id,
            [i.reporter_id, *users_at_site(ctx.db, ctx.ws_id, i.site_id, [SUPERVISOR])],
            type_="reopening",
            resource_type="incident",
            resource_id=i.id,
            title=f"{i.reference} was reopened",
            exclude=ctx.user.id,
        )
    return i


def assessable(ctx: Ctx, incident_id: uuid.UUID) -> Incident:
    i = get_visible(ctx, incident_id, lock=True)
    if i.status not in ASSESSABLE:
        raise conflict("invalid_state", f"A {i.status.replace('_', ' ')} incident cannot be rated")
    return i
