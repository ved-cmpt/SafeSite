"""Hazard register: reporting, triage lifecycle, amendments and closure."""

from __future__ import annotations

import uuid

from sqlalchemy import Select, select

from app.core.errors import ApiError, conflict, forbidden, invalid, not_found
from app.models import Hazard, InspectionAnswer, Site
from app.schemas.common import Page, TransitionIn
from app.schemas.records import HazardCreate, HazardOut, HazardPatch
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

OPEN_STATES = ("submitted", "under_review", "action_required", "monitored", "ready_for_review")
TERMINAL = ("closed", "voided")
STATUS_GROUPS = {
    "open": OPEN_STATES,
    "terminal": TERMINAL,
    # The dashboard's scopes, so a chart segment opens exactly the records it counted.
    "reported": (*OPEN_STATES, *TERMINAL),  # every submitted report (drafts excluded)
    "rated_scope": (*OPEN_STATES, "closed"),  # risk distribution: also excludes voided
}
ALL_STATUSES = (*OPEN_STATES, "draft", *TERMINAL)
EDITABLE_AFTER_SUBMIT = ("title", "category", "location", "description")
AUDIT_FIELDS = (
    "site_id",
    "title",
    "category",
    "location",
    "description",
    "observed_at",
    "immediate_controls",
    "suggested_follow_up",
)
ASSESSABLE = ("submitted", "under_review", "action_required", "monitored", "ready_for_review")
ACTIONABLE = ("under_review", "action_required", "monitored")

# command -> (from states, to state, allowed roles)
TRANSITIONS: dict[str, tuple[tuple[str, ...], str, tuple[str, ...]]] = {
    "submit": (("draft",), "submitted", (WORKER, SUPERVISOR, HSE)),
    "start_review": (("submitted",), "under_review", REVIEWERS),
    "require_action": (("under_review", "monitored"), "action_required", REVIEWERS),
    "monitor": (("under_review",), "monitored", REVIEWERS),
    "request_closure": (("action_required", "monitored"), "ready_for_review", REVIEWERS),
    "close": (("ready_for_review",), "closed", (HSE,)),
    "void": (("submitted", "under_review"), "voided", REVIEWERS),
    "reopen": (("closed", "voided"), "under_review", (HSE,)),
}


def visible(ctx: Ctx) -> Select[Hazard]:
    q = select(Hazard).where(
        Hazard.workspace_id == ctx.ws_id, Hazard.site_id.in_(list(ctx.site_ids))
    )
    # Drafts are private to their reporter; workers only see their own reports.
    q = q.where((Hazard.status != "draft") | (Hazard.reporter_id == ctx.user.id))
    if ctx.role == WORKER:
        q = q.where(Hazard.reporter_id == ctx.user.id)
    return q


def get_visible(ctx: Ctx, hazard_id: uuid.UUID, lock: bool = False) -> Hazard:
    q = visible(ctx).where(Hazard.id == hazard_id)
    if lock:
        q = q.with_for_update()
    row = ctx.db.scalar(q)
    if row is None:
        raise not_found("Hazard")
    return row


def allowed_transitions(ctx: Ctx, h: Hazard) -> list[str]:
    out = []
    for name, (sources, _target, roles) in TRANSITIONS.items():
        if h.status not in sources or ctx.role not in roles:
            continue
        if name == "submit" and h.reporter_id != ctx.user.id:
            continue
        out.append(name)
    return out


def to_out(ctx: Ctx, rows: list[Hazard]) -> list[HazardOut]:
    names = Names(ctx)
    ids = [h.id for h in rows]
    risks = latest_risks(ctx, ids, "hazard_id")
    open_counts = open_action_counts(ctx, ids, "hazard_id")
    out = []
    for h in rows:
        is_reviewer = ctx.role in REVIEWERS
        out.append(
            HazardOut(
                id=h.id,
                reference=h.reference,
                site=names.site(h.site_id),
                reporter=names.user(h.reporter_id),
                title=h.title,
                category=h.category,
                location=h.location,
                description=h.description,
                observed_at=h.observed_at,
                immediate_controls=h.immediate_controls,
                suggested_follow_up=h.suggested_follow_up,
                status=h.status,
                status_reason=h.status_reason,
                reviewed_by=names.user_opt(h.reviewed_by_id),
                closure_reason=h.closure_reason,
                closed_at=h.closed_at,
                submitted_at=h.submitted_at,
                risk=risks.get(h.id),
                open_actions=open_counts.get(h.id, 0),
                version=h.version,
                created_at=h.created_at,
                updated_at=h.updated_at,
                allowed_transitions=allowed_transitions(ctx, h),
                can_edit=(h.status == "draft" and h.reporter_id == ctx.user.id)
                or (is_reviewer and h.status in OPEN_STATES),
                can_assess=is_reviewer and h.status in ASSESSABLE,
                can_add_action=is_reviewer and h.status in ACTIONABLE,
            )
        )
    return out


def list_hazards(
    ctx: Ctx,
    p: ListParams,
    *,
    category: str | None = None,
    risk_band: str | None = None,
    reporter_id: uuid.UUID | None = None,
    mine: bool = False,
) -> Page[HazardOut]:
    q = visible(ctx)
    if p.site_id:
        q = q.where(Hazard.site_id == p.site_id)
    statuses = p.statuses(STATUS_GROUPS, ALL_STATUSES)
    if statuses:
        q = q.where(Hazard.status.in_(statuses))
    if category:
        q = q.where(Hazard.category.in_(category.split(",")))
    if risk_band:
        band = latest_band_subquery("hazard_id")
        bands = risk_band.split(",")
        cond = band.in_([b for b in bands if b != "unassessed"])
        if "unassessed" in bands:
            cond = cond | band.is_(None)
        q = q.where(cond)
    if reporter_id:
        q = q.where(Hazard.reporter_id == reporter_id)
    if mine:
        q = q.where(Hazard.reporter_id == ctx.user.id)
    q = apply_text_search(q, p.q, Hazard.reference, Hazard.title, Hazard.location)
    q = apply_date_range(ctx, q, Hazard.observed_at, p)
    q = apply_sort(
        q,
        p.sort,
        {
            "observed_at": Hazard.observed_at,
            "reference": Hazard.reference,
            "status": Hazard.status,
            "title": Hazard.title,
            "updated_at": Hazard.updated_at,
        },
        "-observed_at",
        Hazard.id,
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


def _validate_submission(h: Hazard) -> None:
    require_text(h.title, "title", "Title", 5)
    require_text(h.description, "description", "Description", 15)


def create(ctx: Ctx, data: HazardCreate) -> Hazard:
    if ctx.role not in (WORKER, SUPERVISOR, HSE):
        raise forbidden("This role cannot report hazards")
    site = _active_site(ctx, data.site_id)
    if data.observed_at > ctx.now:
        raise invalid("observed_at", "Observation time cannot be in the future")
    consume_quota(ctx)
    answer: InspectionAnswer | None = None
    if data.inspection_answer_id:
        answer = _finding_for_link(ctx, data.inspection_answer_id, site.id)
    h = Hazard(
        workspace_id=ctx.ws_id,
        reference=next_reference(ctx.db, ctx.ws_id, "HAZ"),
        site_id=site.id,
        reporter_id=ctx.user.id,
        title=data.title,
        category=data.category,
        location=data.location,
        description=data.description,
        observed_at=data.observed_at,
        immediate_controls=data.immediate_controls,
        suggested_follow_up=data.suggested_follow_up,
        status="draft",
        is_synthetic=True,
        created_at=ctx.now,
        updated_at=ctx.now,
    )
    if data.submit:
        _validate_submission(h)
        h.status = "submitted"
        h.submitted_at = ctx.now
    else:
        require_text(h.title, "title", "Title", 3)
    ctx.db.add(h)
    ctx.db.flush()
    audit(ctx, "hazard", h.id, "created", after={"status": h.status, **snapshot(h, AUDIT_FIELDS)})
    if answer is not None:
        answer.linked_hazard_id = h.id
        audit(
            ctx,
            "inspection",
            answer.inspection_id,
            "finding_linked_hazard",
            after={"hazard": h.reference},
        )
    if h.status == "submitted":
        _notify_new(ctx, h)
    return h


def _finding_for_link(ctx: Ctx, answer_id: uuid.UUID, site_id: uuid.UUID) -> InspectionAnswer:
    from app.models import Inspection

    ctx.require_role(*REVIEWERS)
    row = ctx.db.execute(
        select(InspectionAnswer, Inspection)
        .join(Inspection, Inspection.id == InspectionAnswer.inspection_id)
        .where(InspectionAnswer.id == answer_id, InspectionAnswer.workspace_id == ctx.ws_id)
        .with_for_update(of=InspectionAnswer)
    ).first()
    if row is None or row[1].site_id not in ctx.site_ids:
        raise not_found("Inspection finding")
    answer, inspection = row
    if answer.result != "fail":
        raise conflict("not_a_failure", "Only failed items can be linked to a hazard")
    if inspection.site_id != site_id:
        raise invalid("site_id", "The hazard must be on the same site as the inspection")
    return answer


def _notify_new(ctx: Ctx, h: Hazard) -> None:
    notify(
        ctx.db,
        ctx.ws_id,
        users_at_site(ctx.db, ctx.ws_id, h.site_id, [SUPERVISOR]),
        type_="new_report",
        resource_type="hazard",
        resource_id=h.id,
        title=f"New hazard {h.reference}: {h.title}",
        exclude=ctx.user.id,
    )


def patch(ctx: Ctx, hazard_id: uuid.UUID, data: HazardPatch) -> Hazard:
    h = get_visible(ctx, hazard_id, lock=True)
    check_version(h, data.expected_version)
    changes = data.model_dump(exclude_unset=True, exclude={"expected_version"})
    if h.status == "draft":
        if h.reporter_id != ctx.user.id:
            raise forbidden("Only the reporter can edit a draft")
    elif h.status in OPEN_STATES and ctx.role in REVIEWERS:
        blocked = set(changes) - set(EDITABLE_AFTER_SUBMIT)
        if blocked:
            raise ApiError(
                422,
                "validation_error",
                "These fields cannot change after submission",
                dict.fromkeys(blocked, "Locked after submission"),
            )
    else:
        raise forbidden("This report can no longer be edited")
    if "site_id" in changes and changes["site_id"] is not None:
        _active_site(ctx, changes["site_id"])
    if changes.get("observed_at") and changes["observed_at"] > ctx.now:
        raise invalid("observed_at", "Observation time cannot be in the future")
    changes = {k: v for k, v in changes.items() if v is not None and getattr(h, k) != v}
    if not changes:
        return h
    before = snapshot(h, changes)
    for k, v in changes.items():
        setattr(h, k, v)
    if h.status != "draft":
        _validate_submission(h)
    bump(h)
    h.updated_at = ctx.now
    audit(
        ctx,
        "hazard",
        h.id,
        "amended" if h.status != "draft" else "draft_edited",
        before=before,
        after=changes,
    )
    return h


def transition(ctx: Ctx, hazard_id: uuid.UUID, data: TransitionIn) -> Hazard:
    spec = TRANSITIONS.get(data.action)
    if spec is None:
        raise invalid("action", "Unknown action")
    sources, target, roles = spec
    h = get_visible(ctx, hazard_id, lock=True)
    check_version(h, data.expected_version)
    if ctx.role not in roles:
        raise forbidden()
    if h.status not in sources:
        raise conflict(
            "invalid_transition",
            f"Cannot {data.action.replace('_', ' ')} a hazard that is {h.status.replace('_', ' ')}",
        )
    before_status = h.status
    reason = data.reason.strip()
    latest = risk.latest(ctx, hazard_id=h.id)

    if data.action == "submit":
        if h.reporter_id != ctx.user.id:
            raise forbidden("Only the reporter can submit this draft")
        site = ctx.db.get(Site, h.site_id)
        if site is None or site.status != "active":
            raise conflict("site_archived", "This site is archived and does not accept new records")
        _validate_submission(h)
        h.submitted_at = ctx.now
    elif data.action == "start_review":
        h.reviewed_by_id = ctx.user.id
        h.reviewed_at = ctx.now
    elif data.action in ("require_action", "monitor"):
        if latest is None:
            raise conflict("assessment_required", "Record a risk rating before triage")
        if risk.needs_hse_review(latest):
            raise conflict(
                "hse_review_required",
                f"This {latest.band} rating needs HSE coordinator review first",
            )
        if data.action == "monitor":
            require_text(reason, "reason", "Monitoring rationale", 10)
            h.status_reason = reason
    elif data.action == "request_closure":
        gate = action_gate(ctx.db, ctx.ws_id, hazard_id=h.id)
        require_actions_resolved(gate, need_at_least_one=h.status == "action_required")
    elif data.action == "close":
        gate = action_gate(ctx.db, ctx.ws_id, hazard_id=h.id)
        require_actions_resolved(gate, need_at_least_one=False)
        if risk.needs_hse_review(latest):
            raise conflict("hse_review_required", "The latest risk rating needs HSE review")
        h.closure_reason = reason
        h.closed_by_id = ctx.user.id
        h.closed_at = ctx.now
    elif data.action == "void":
        require_text(reason, "reason", "Void reason", 10)
        h.status_reason = reason
    elif data.action == "reopen":
        require_text(reason, "reason", "Reopen reason", 10)
        h.status_reason = reason
        h.closed_at = None
        h.closed_by_id = None

    h.status = target
    bump(h)
    h.updated_at = ctx.now
    audit(
        ctx,
        "hazard",
        h.id,
        data.action,
        before={"status": before_status},
        after={"status": target},
        reason=reason,
    )
    if data.action == "submit":
        _notify_new(ctx, h)
    elif data.action == "close":
        notify(
            ctx.db,
            ctx.ws_id,
            [h.reporter_id],
            type_="closure",
            resource_type="hazard",
            resource_id=h.id,
            title=f"{h.reference} was closed",
            exclude=ctx.user.id,
        )
    elif data.action == "reopen":
        recipients = [h.reporter_id, *users_at_site(ctx.db, ctx.ws_id, h.site_id, [SUPERVISOR])]
        notify(
            ctx.db,
            ctx.ws_id,
            recipients,
            type_="reopening",
            resource_type="hazard",
            resource_id=h.id,
            title=f"{h.reference} was reopened",
            exclude=ctx.user.id,
        )
    return h


def assessable(ctx: Ctx, hazard_id: uuid.UUID) -> Hazard:
    h = get_visible(ctx, hazard_id, lock=True)
    if h.status not in ASSESSABLE:
        raise conflict("invalid_state", f"A {h.status.replace('_', ' ')} hazard cannot be rated")
    return h
