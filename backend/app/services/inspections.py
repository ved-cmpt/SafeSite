"""Versioned inspection templates and inspections with finding dispositions."""

from __future__ import annotations

import uuid
from collections import defaultdict

from sqlalchemy import Select, func, select

from app.core.errors import conflict, forbidden, invalid, not_found
from app.models import (
    CorrectiveAction,
    Inspection,
    InspectionAnswer,
    InspectionTemplate,
    Site,
    TemplateItem,
    TemplateVersion,
)
from app.schemas.common import Page, Ref, TransitionIn
from app.schemas.inspections import (
    AnswerIn,
    AnswerOut,
    InspectionCreate,
    InspectionDetail,
    InspectionOut,
    InspectionSummary,
    LinkedActionOut,
    TemplateCreate,
    TemplateItemIn,
    TemplateItemOut,
    TemplateOut,
    TemplateVersionCreate,
    TemplateVersionOut,
)
from app.services.common import (
    ADMIN,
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
    require_member,
    require_text,
    users_at_site,
)
from app.services.gates import RESOLVED_ACTION_STATES, action_gate, require_actions_resolved
from app.services.lookup import Names
from app.services.paging import (
    ListParams,
    apply_date_range,
    apply_sort,
    apply_text_search,
    paginate,
)

ALL_STATUSES = ("scheduled", "in_progress", "submitted", "reviewed", "closed")
STATUS_GROUPS: dict[str, tuple[str, ...]] = {
    "open": ("scheduled", "in_progress", "submitted", "reviewed")
}
TEMPLATE_MANAGERS = (HSE, ADMIN)

TRANSITIONS: dict[str, tuple[tuple[str, ...], str, tuple[str, ...]]] = {
    "start": (("scheduled",), "in_progress", REVIEWERS),
    "submit": (("in_progress",), "submitted", REVIEWERS),
    "review": (("submitted",), "reviewed", (HSE,)),
    "close": (("reviewed",), "closed", (HSE,)),
}


# ---------------------------------------------------------------- templates


def _items_for(ctx: Ctx, version_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[TemplateItem]]:
    out: dict[uuid.UUID, list[TemplateItem]] = defaultdict(list)
    if version_ids:
        for item in ctx.db.scalars(
            select(TemplateItem)
            .where(TemplateItem.version_id.in_(version_ids))
            .order_by(TemplateItem.version_id, TemplateItem.position)
        ):
            out[item.version_id].append(item)
    return out


def list_templates(ctx: Ctx) -> list[TemplateOut]:
    if ctx.role == WORKER:
        raise forbidden("Inspections are managed by supervisors and HSE coordinators")
    templates = list(
        ctx.db.scalars(
            select(InspectionTemplate)
            .where(InspectionTemplate.workspace_id == ctx.ws_id)
            .order_by(InspectionTemplate.title)
        )
    )
    versions = list(
        ctx.db.scalars(
            select(TemplateVersion)
            .where(TemplateVersion.workspace_id == ctx.ws_id)
            .order_by(TemplateVersion.template_id, TemplateVersion.version.desc())
        )
    )
    usage = dict(
        ctx.db.execute(
            select(Inspection.template_version_id, func.count())
            .where(Inspection.workspace_id == ctx.ws_id)
            .group_by(Inspection.template_version_id)
        ).tuples()
    )
    items = _items_for(ctx, [v.id for v in versions])
    by_template: dict[uuid.UUID, list[TemplateVersion]] = defaultdict(list)
    for v in versions:
        by_template[v.template_id].append(v)
    out = []
    for t in templates:
        vs = by_template[t.id]
        published = next(v for v in vs if v.version == t.published_version)
        out.append(
            TemplateOut(
                id=t.id,
                title=t.title,
                description=t.description,
                published_version=t.published_version,
                published_version_id=published.id,
                item_count=len(items[published.id]),
                versions=[
                    TemplateVersionOut(
                        id=v.id,
                        version=v.version,
                        title=v.title,
                        change_note=v.change_note,
                        created_at=v.created_at,
                        items=[TemplateItemOut.model_validate(i) for i in items[v.id]],
                        inspections_using=int(usage.get(v.id, 0)),
                    )
                    for v in vs
                ],
            )
        )
    return out


def _add_version(
    ctx: Ctx, template: InspectionTemplate, version: int, note: str, items: list[TemplateItemIn]
) -> TemplateVersion:
    v = TemplateVersion(
        workspace_id=ctx.ws_id,
        template_id=template.id,
        version=version,
        title=template.title,
        change_note=note,
        created_by_id=ctx.user.id,
        created_at=ctx.now,
    )
    ctx.db.add(v)
    ctx.db.flush()
    for pos, item in enumerate(items, start=1):
        ctx.db.add(
            TemplateItem(
                workspace_id=ctx.ws_id,
                version_id=v.id,
                position=pos,
                question=item.question,
                category=item.category,
                required=item.required,
            )
        )
    return v


def create_template(ctx: Ctx, data: TemplateCreate) -> InspectionTemplate:
    ctx.require_role(*TEMPLATE_MANAGERS, message="Only HSE coordinators manage templates")
    consume_quota(ctx)
    t = InspectionTemplate(
        workspace_id=ctx.ws_id,
        title=data.title,
        description=data.description,
        published_version=1,
        created_at=ctx.now,
        updated_at=ctx.now,
    )
    ctx.db.add(t)
    ctx.db.flush()
    _add_version(ctx, t, 1, "Initial version", data.items)
    audit(ctx, "template", t.id, "created", after={"title": t.title, "items": len(data.items)})
    return t


def create_version(
    ctx: Ctx, template_id: uuid.UUID, data: TemplateVersionCreate
) -> TemplateVersion:
    ctx.require_role(*TEMPLATE_MANAGERS, message="Only HSE coordinators manage templates")
    t = ctx.db.scalar(
        select(InspectionTemplate)
        .where(InspectionTemplate.id == template_id, InspectionTemplate.workspace_id == ctx.ws_id)
        .with_for_update()
    )
    if t is None:
        raise not_found("Template")
    consume_quota(ctx)
    latest = (
        ctx.db.scalar(
            select(func.max(TemplateVersion.version)).where(TemplateVersion.template_id == t.id)
        )
        or 0
    )
    v = _add_version(ctx, t, latest + 1, data.change_note, data.items)
    before = t.published_version
    t.published_version = v.version
    t.updated_at = ctx.now
    audit(
        ctx,
        "template",
        t.id,
        "version_published",
        before={"published_version": before},
        after={"published_version": v.version, "items": len(data.items)},
        reason=data.change_note,
    )
    return v


# ---------------------------------------------------------------- inspections


def visible(ctx: Ctx) -> Select[Inspection]:
    q = select(Inspection).where(
        Inspection.workspace_id == ctx.ws_id, Inspection.site_id.in_(list(ctx.site_ids))
    )
    if ctx.role == WORKER:
        q = q.where(Inspection.inspector_id == ctx.user.id)
    return q


def get_visible(ctx: Ctx, inspection_id: uuid.UUID, lock: bool = False) -> Inspection:
    q = visible(ctx).where(Inspection.id == inspection_id)
    if lock:
        q = q.with_for_update()
    row = ctx.db.scalar(q)
    if row is None:
        raise not_found("Inspection")
    return row


def _answers(ctx: Ctx, ids: list[uuid.UUID]) -> dict[uuid.UUID, list[InspectionAnswer]]:
    out: dict[uuid.UUID, list[InspectionAnswer]] = defaultdict(list)
    if ids:
        for a in ctx.db.scalars(
            select(InspectionAnswer).where(InspectionAnswer.inspection_id.in_(ids))
        ):
            out[a.inspection_id].append(a)
    return out


def _actions_by_answer(
    ctx: Ctx, answer_ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[CorrectiveAction]]:
    out: dict[uuid.UUID, list[CorrectiveAction]] = defaultdict(list)
    if answer_ids:
        for a in ctx.db.scalars(
            select(CorrectiveAction)
            .where(CorrectiveAction.inspection_answer_id.in_(answer_ids))
            .order_by(CorrectiveAction.reference)
        ):
            assert a.inspection_answer_id is not None
            out[a.inspection_answer_id].append(a)
    return out


def _is_disposed(answer: InspectionAnswer, actions: list[CorrectiveAction]) -> bool:
    if answer.result != "fail":
        return True
    has_action = any(a.status != "canceled" or a.cancel_disposition for a in actions)
    return has_action or answer.linked_hazard_id is not None or bool(answer.disposition_note)


def _summary(
    items: list[TemplateItem],
    answers: list[InspectionAnswer],
    actions: dict[uuid.UUID, list[CorrectiveAction]],
) -> InspectionSummary:
    by_item = {a.item_id: a for a in answers}
    passed = sum(1 for a in answers if a.result == "pass")
    failed = sum(1 for a in answers if a.result == "fail")
    na = sum(1 for a in answers if a.result == "na")
    open_findings = 0
    for a in answers:
        if a.result != "fail":
            continue
        acts = actions.get(a.id, [])
        unresolved = [x for x in acts if x.required and x.status not in RESOLVED_ACTION_STATES]
        if unresolved or not _is_disposed(a, acts):
            open_findings += 1
    return InspectionSummary(
        total_items=len(items),
        answered=len(answers),
        required_unanswered=sum(1 for i in items if i.required and i.id not in by_item),
        passed=passed,
        failed=failed,
        not_applicable=na,
        pass_percentage=round(100 * passed / (passed + failed), 1) if passed + failed else None,
        open_findings=open_findings,
    )


def allowed_transitions(ctx: Ctx, ins: Inspection) -> list[str]:
    out = []
    for name, (sources, _t, roles) in TRANSITIONS.items():
        if ins.status in sources and ctx.role in roles:
            out.append(name)
    return out


def _can_answer(ctx: Ctx, ins: Inspection) -> bool:
    return ins.status == "in_progress" and (
        ins.inspector_id == ctx.user.id or ctx.role in REVIEWERS
    )


def to_out(ctx: Ctx, rows: list[Inspection], detail: bool = False) -> list[InspectionDetail]:
    names = Names(ctx)
    versions = {
        v.id: v
        for v in ctx.db.scalars(
            select(TemplateVersion).where(
                TemplateVersion.id.in_([r.template_version_id for r in rows])
            )
        )
    }
    items = _items_for(ctx, list(versions))
    answers = _answers(ctx, [r.id for r in rows])
    actions = _actions_by_answer(ctx, [a.id for lst in answers.values() for a in lst])
    hazard_refs: dict[uuid.UUID, str] = {}
    linked = [a.linked_hazard_id for lst in answers.values() for a in lst if a.linked_hazard_id]
    if linked:
        from app.models import Hazard

        hazard_refs = dict(
            ctx.db.execute(
                select(Hazard.id, Hazard.reference).where(Hazard.id.in_(linked))
            ).tuples()
        )
    out = []
    for ins in rows:
        v = versions[ins.template_version_id]
        v_items = items[v.id]
        ans = answers[ins.id]
        answer_rows: list[AnswerOut] = []
        if detail:
            by_item = {a.item_id: a for a in ans}
            for item in v_items:
                a = by_item.get(item.id)
                acts = actions.get(a.id, []) if a else []
                answer_rows.append(
                    AnswerOut(
                        id=a.id if a else None,
                        item=TemplateItemOut.model_validate(item),
                        result=a.result if a else None,
                        notes=a.notes if a else "",
                        answered_by=names.user(a.answered_by_id) if a else None,
                        answered_at=a.answered_at if a else None,
                        linked_hazard=Ref(
                            id=a.linked_hazard_id,
                            name=hazard_refs.get(a.linked_hazard_id, "Hazard"),
                        )
                        if a and a.linked_hazard_id
                        else None,
                        disposition_note=a.disposition_note if a else "",
                        disposition_by=names.user_opt(a.disposition_by_id) if a else None,
                        actions=[LinkedActionOut.model_validate(x) for x in acts],
                        disposed=_is_disposed(a, acts) if a else True,
                    )
                )
        out.append(
            InspectionDetail(
                id=ins.id,
                reference=ins.reference,
                site=names.site(ins.site_id),
                template=Ref(id=v.template_id, name=v.title),
                template_version=v.version,
                inspector=names.user(ins.inspector_id),
                area=ins.area,
                scheduled_for=ins.scheduled_for,
                started_at=ins.started_at,
                submitted_at=ins.submitted_at,
                reviewed_by=names.user_opt(ins.reviewed_by_id),
                reviewed_at=ins.reviewed_at,
                closed_at=ins.closed_at,
                status=ins.status,
                version=ins.version,
                summary=_summary(v_items, ans, actions),
                created_at=ins.created_at,
                allowed_transitions=allowed_transitions(ctx, ins),
                can_answer=_can_answer(ctx, ins),
                can_dispose=ctx.role == HSE and ins.status in ("submitted", "reviewed"),
                can_add_action=ctx.role in REVIEWERS
                and ins.status in ("in_progress", "submitted", "reviewed"),
                answers=answer_rows,
            )
        )
    return out


def list_inspections(
    ctx: Ctx, p: ListParams, template_id: uuid.UUID | None = None, by_submitted: bool = False
) -> Page[InspectionOut]:
    q = visible(ctx)
    if p.site_id:
        q = q.where(Inspection.site_id == p.site_id)
    statuses = p.statuses(STATUS_GROUPS, ALL_STATUSES)
    if statuses:
        q = q.where(Inspection.status.in_(statuses))
    if template_id:
        q = q.where(
            Inspection.template_version_id.in_(
                select(TemplateVersion.id).where(TemplateVersion.template_id == template_id)
            )
        )
    if by_submitted:
        # Report date for inspections is the submitted date (FR-08).
        q = apply_date_range(
            ctx, q.where(Inspection.submitted_at.is_not(None)), Inspection.submitted_at, p
        )
    else:
        if p.from_:
            q = q.where(Inspection.scheduled_for >= p.from_)
        if p.to:
            q = q.where(Inspection.scheduled_for <= p.to)
    q = apply_text_search(q, p.q, Inspection.reference, Inspection.area)
    q = apply_sort(
        q,
        p.sort,
        {
            "scheduled_for": Inspection.scheduled_for,
            "reference": Inspection.reference,
            "status": Inspection.status,
        },
        "-scheduled_for",
        Inspection.id,
    )
    rows, total = paginate(ctx, q, p)
    items: list[InspectionOut] = list(to_out(ctx, rows))
    return Page(items=items, total=total, page=p.page, page_size=p.page_size)


def detail(ctx: Ctx, inspection_id: uuid.UUID) -> InspectionDetail:
    return to_out(ctx, [get_visible(ctx, inspection_id)], detail=True)[0]


def create(ctx: Ctx, data: InspectionCreate) -> Inspection:
    ctx.require_role(
        *REVIEWERS, message="Only supervisors and HSE coordinators schedule inspections"
    )
    site = ctx.db.scalar(
        select(Site).where(Site.id == data.site_id, Site.workspace_id == ctx.ws_id)
    )
    if site is None or site.id not in ctx.site_ids:
        raise invalid("site_id", "Choose a site you are assigned to")
    if site.status != "active":
        raise invalid("site_id", "This site is archived and does not accept new records")
    t = ctx.db.scalar(
        select(InspectionTemplate).where(
            InspectionTemplate.id == data.template_id, InspectionTemplate.workspace_id == ctx.ws_id
        )
    )
    if t is None:
        raise invalid("template_id", "Choose a template")
    inspector = require_member(ctx, data.inspector_id, site.id, "inspector_id")
    if inspector.role not in REVIEWERS:
        raise invalid("inspector_id", "Inspectors must be supervisors or HSE coordinators")
    version = ctx.db.scalar(
        select(TemplateVersion).where(
            TemplateVersion.template_id == t.id, TemplateVersion.version == t.published_version
        )
    )
    assert version is not None
    consume_quota(ctx)
    ins = Inspection(
        workspace_id=ctx.ws_id,
        reference=next_reference(ctx.db, ctx.ws_id, "INS"),
        site_id=site.id,
        template_version_id=version.id,
        inspector_id=inspector.id,
        area=data.area,
        scheduled_for=data.scheduled_for,
        status="scheduled",
        created_by_id=ctx.user.id,
        created_at=ctx.now,
        updated_at=ctx.now,
    )
    ctx.db.add(ins)
    ctx.db.flush()
    audit(
        ctx,
        "inspection",
        ins.id,
        "scheduled",
        after={
            "template": t.title,
            "version": version.version,
            "area": ins.area,
            "scheduled_for": ins.scheduled_for,
        },
    )
    notify(
        ctx.db,
        ctx.ws_id,
        [inspector.id],
        type_="assignment",
        resource_type="inspection",
        resource_id=ins.id,
        title=f"{ins.reference} scheduled: {t.title} — {ins.area}",
        exclude=ctx.user.id,
    )
    return ins


def _item_in_version(ctx: Ctx, ins: Inspection, item_id: uuid.UUID) -> TemplateItem:
    item = ctx.db.scalar(
        select(TemplateItem).where(
            TemplateItem.id == item_id, TemplateItem.version_id == ins.template_version_id
        )
    )
    if item is None:
        raise not_found("Checklist item")
    return item


def answer(
    ctx: Ctx, inspection_id: uuid.UUID, item_id: uuid.UUID, data: AnswerIn
) -> InspectionAnswer:
    ins = get_visible(ctx, inspection_id, lock=True)
    if not _can_answer(ctx, ins):
        if ins.status != "in_progress":
            raise conflict(
                "invalid_state", "Answers can only change while the inspection is in progress"
            )
        raise forbidden("Only the inspector or a reviewer can record answers")
    _item_in_version(ctx, ins, item_id)
    if data.result == "fail":
        require_text(data.notes, "notes", "An observation", 5)
    elif data.result == "na":
        require_text(data.notes, "notes", "A not-applicable rationale", 5)
    existing = ctx.db.scalar(
        select(InspectionAnswer)
        .where(InspectionAnswer.inspection_id == ins.id, InspectionAnswer.item_id == item_id)
        .with_for_update()
    )
    if existing is not None:
        linked = ctx.db.scalar(
            select(func.count()).where(CorrectiveAction.inspection_answer_id == existing.id)
        )
        if data.result != "fail" and (linked or existing.linked_hazard_id):
            raise conflict(
                "finding_has_links",
                "This finding already has a linked action or hazard, so it must stay a failure",
            )
        before = {"result": existing.result, "notes": existing.notes}
        existing.result = data.result
        existing.notes = data.notes
        existing.answered_by_id = ctx.user.id
        existing.answered_at = ctx.now
        row = existing
    else:
        before = None
        row = InspectionAnswer(
            workspace_id=ctx.ws_id,
            inspection_id=ins.id,
            item_id=item_id,
            result=data.result,
            notes=data.notes,
            answered_by_id=ctx.user.id,
            answered_at=ctx.now,
        )
        ctx.db.add(row)
    ctx.db.flush()
    audit(
        ctx,
        "inspection",
        ins.id,
        "answer_recorded",
        before=before,
        after={"item_id": item_id, "result": data.result, "notes": data.notes},
    )
    ins.updated_at = ctx.now
    return row


def dispose(ctx: Ctx, inspection_id: uuid.UUID, item_id: uuid.UUID, note: str) -> InspectionAnswer:
    ins = get_visible(ctx, inspection_id, lock=True)
    if ctx.role != HSE:
        raise forbidden("Only HSE coordinators record finding dispositions")
    if ins.status not in ("submitted", "reviewed"):
        raise conflict("invalid_state", "Dispositions are recorded after submission")
    row = ctx.db.scalar(
        select(InspectionAnswer)
        .where(InspectionAnswer.inspection_id == ins.id, InspectionAnswer.item_id == item_id)
        .with_for_update()
    )
    if row is None or row.result != "fail":
        raise conflict("not_a_failure", "Only failed items need a disposition")
    row.disposition_note = require_text(note, "note", "Disposition", 10)
    row.disposition_by_id = ctx.user.id
    row.disposition_at = ctx.now
    audit(
        ctx,
        "inspection",
        ins.id,
        "finding_disposed",
        after={"item_id": item_id},
        reason=row.disposition_note,
    )
    return row


def transition(ctx: Ctx, inspection_id: uuid.UUID, data: TransitionIn) -> Inspection:
    spec = TRANSITIONS.get(data.action)
    if spec is None:
        raise invalid("action", "Unknown action")
    sources, target, roles = spec
    ins = get_visible(ctx, inspection_id, lock=True)
    check_version(ins, data.expected_version)
    if ctx.role not in roles:
        raise forbidden()
    if ins.status not in sources:
        raise conflict(
            "invalid_transition",
            f"Cannot {data.action} an inspection that is {ins.status.replace('_', ' ')}",
        )
    before = ins.status
    answers = list(
        ctx.db.scalars(select(InspectionAnswer).where(InspectionAnswer.inspection_id == ins.id))
    )
    if data.action == "start":
        ins.started_at = ctx.now
    elif data.action == "submit":
        if ins.inspector_id != ctx.user.id and ctx.role != SUPERVISOR and ctx.role != HSE:
            raise forbidden()
        items = list(
            ctx.db.scalars(
                select(TemplateItem).where(TemplateItem.version_id == ins.template_version_id)
            )
        )
        answered = {a.item_id for a in answers}
        missing = [i.position for i in items if i.required and i.id not in answered]
        if missing:
            raise conflict(
                "required_items_unanswered",
                f"Answer every required item first ({len(missing)} remaining)",
            )
        ins.submitted_at = ctx.now
    elif data.action == "review":
        actions = _actions_by_answer(ctx, [a.id for a in answers])
        undisposed = [a for a in answers if not _is_disposed(a, actions.get(a.id, []))]
        if undisposed:
            raise conflict(
                "findings_undisposed",
                f"{len(undisposed)} failed item(s) need a linked action, hazard or HSE disposition",
            )
        ins.reviewed_by_id = ctx.user.id
        ins.reviewed_at = ctx.now
    elif data.action == "close":
        gate = action_gate(ctx.db, ctx.ws_id, answer_ids=[a.id for a in answers])
        require_actions_resolved(gate, need_at_least_one=False)
        ins.closed_by_id = ctx.user.id
        ins.closed_at = ctx.now
    ins.status = target
    bump(ins)
    ins.updated_at = ctx.now
    audit(
        ctx,
        "inspection",
        ins.id,
        data.action,
        before={"status": before},
        after={"status": target},
        reason=data.reason,
    )
    if data.action == "submit":
        fails = sum(1 for a in answers if a.result == "fail")
        notify(
            ctx.db,
            ctx.ws_id,
            users_at_site(ctx.db, ctx.ws_id, ins.site_id, [HSE]),
            type_="verification_requested",
            priority="high" if fails else "normal",
            resource_type="inspection",
            resource_id=ins.id,
            title=f"{ins.reference} submitted for review"
            + (f" with {fails} failed item(s)" if fails else ""),
            exclude=ctx.user.id,
        )
    return ins
