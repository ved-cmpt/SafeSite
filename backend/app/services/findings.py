"""Findings: a saved, versioned record of what the data showed and what review is proposed.

The numbers are always computed on the server by the same functions as the Research view and
the dashboard; the client only chooses the source and filters. A finding never creates a
hazard or an action: it is a proposed review. Research and demo data are never combined.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import date
from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy import Select, select

from app.core.errors import ApiError, conflict, invalid, not_found
from app.exports.safe import lower_first
from app.models import Finding
from app.research import catalog
from app.research.summary import SelectionError, summarize
from app.research.summary import select as research_select
from app.schemas.findings import FindingCreate, FindingDetail, FindingOut, FindingPatch
from app.services import dashboard
from app.services.common import (
    ADMIN,
    REVIEWERS,
    Ctx,
    audit,
    consume_quota,
    next_reference,
)
from app.services.lookup import Names

DEMO_SOURCE_KEY = "demo-workspace"
HAZARD_LABELS = {
    "fall": "Fall",
    "struck_by": "Struck-by",
    "electrical": "Electrical",
    "equipment": "Equipment",
    "ergonomics": "Ergonomics",
    "environmental": "Environmental",
    "other": "Other",
}
DEFAULT_VERIFICATION = (
    "A second reviewer reopens the saved evidence, re-runs the same filters and checks the "
    "counts against the source table before the review is scheduled."
)


def require_read(ctx: Ctx) -> None:
    ctx.require_role(*REVIEWERS, ADMIN, message="Findings are available to reviewers")


def require_write(ctx: Ctx) -> None:
    ctx.require_role(*REVIEWERS, message="Only supervisors and HSE coordinators save findings")


# ----------------------------------------------------------------- evidence (computed)


def research_evidence(filters: dict[str, Any]) -> dict[str, Any]:
    ds = catalog.get(filters.get("dataset"))
    try:
        sel = research_select(ds, filters.get("periods"), filters.get("categories"))
    except SelectionError as exc:
        raise invalid(exc.field, str(exc)) from exc
    s = summarize(ds, sel)
    f = s["answer"]["finding"]
    unit = lower_first(ds.meta["unit"])
    return {
        "source_key": ds.key,
        "source_label": f"{ds.meta['title']} (public data, {ds.meta['publisher']})",
        "source_version": ds.version,
        "filters": {"dataset": ds.key, **sel.as_dict()},
        "measure": f"Share of {unit}",
        "category": f["label"] if f else None,
        "numerator": f["numerator"] if f else None,
        "denominator": f["denominator"] if f else s["observations"],
        "period_label": f["period"] if f else "—",
        "answer": s["answer"],
        "snapshot": {
            "kind": "research",
            "dataset": s["dataset"]["title"],
            "unit": ds.meta["unit"],
            "selection": s["selection"],
            "observations": s["observations"],
            "unknown_cells": s["unknown_cells"],
            "categories": s["categories"],
            "by_period": s["by_period"],
            "comparisons": s["comparisons"],
            "answer": s["answer"],
            "licence": ds.meta["licence"]["attribution"],
        },
    }


def operational_evidence(ctx: Ctx, filters: dict[str, Any]) -> dict[str, Any]:
    site_id = uuid.UUID(filters["site_id"]) if filters.get("site_id") else None
    from_ = date.fromisoformat(filters["from"]) if filters.get("from") else None
    to = date.fromisoformat(filters["to"]) if filters.get("to") else None
    d = dashboard.build(ctx, site_id, from_, to, None)
    totals = sorted(d["hazard_category_totals"], key=lambda c: (-c["count"], c["category"]))
    total = sum(c["count"] for c in totals)
    top = totals[0] if totals and totals[0]["count"] > 0 else None
    fd = d["filters"]
    period = f"{fd['from'].isoformat()} to {fd['to'].isoformat()}"
    fingerprint = hashlib.sha256(json.dumps(totals, sort_keys=True).encode()).hexdigest()[:12]
    label = HAZARD_LABELS.get(top["category"], top["category"]) if top else None
    return {
        "source_key": DEMO_SOURCE_KEY,
        "source_label": "Demo workspace records (fictional)",
        "source_version": f"records+{fingerprint}",
        "filters": {
            "site_id": str(site_id) if site_id else None,
            "from": fd["from"].isoformat(),
            "to": fd["to"].isoformat(),
        },
        "measure": "Share of hazards reported, by category (date observed)",
        "category": label,
        "numerator": top["count"] if top else None,
        "denominator": total,
        "period_label": period,
        "answer": {
            "headline": (
                f"{label} was the most reported hazard category: {top['count']} of {total} "
                f"hazards observed {period}."
                if top
                else f"No hazards were reported {period}."
            ),
            "uncertainty": [
                "Counts reflect what was reported, not every hazard on site.",
                f"{d['risk_distribution']['unassessed']} hazard(s) in the period are unassessed.",
                "No exposure data (hours worked), so these are counts, not rates.",
            ],
            "next_checks": [
                f"Supervisor reviews the {label.lower() if label else 'reported'} hazards on site "
                "and checks that controls are in place."
            ],
        },
        "snapshot": {
            "kind": "operational",
            "filters": jsonable_encoder(fd),
            "category_totals": totals,
            "hazards_reported": d["period"]["hazards_reported"],
            "risk_distribution": jsonable_encoder(d["risk_distribution"]),
            "as_of": d["as_of"].isoformat(),
            "synthetic": True,
        },
    }


def evidence_for(ctx: Ctx, source_type: str, filters: dict[str, Any]) -> dict[str, Any]:
    if source_type == "research":
        return research_evidence(filters)
    return operational_evidence(ctx, filters)


def current_version(ctx: Ctx, f: Finding) -> str | None:
    try:
        return str(evidence_for(ctx, f.source_type, f.filters)["source_version"])
    except ApiError:
        return None


# ----------------------------------------------------------------- read


def _share(n: int | None, d: int | None) -> float | None:
    return round(100 * n / d, 1) if n is not None and d else None


def to_out(ctx: Ctx, f: Finding, names: Names, latest: bool, check: bool = True) -> FindingOut:
    current = current_version(ctx, f) if check else None
    return FindingOut(
        id=f.id,
        reference=f.reference,
        version=f.version,
        revision=f.revision,
        status=f.status,
        is_latest=latest,
        source_type=f.source_type,
        source_key=f.source_key,
        source_label=f.source_label,
        source_version=f.source_version,
        current_source_version=current,
        source_changed=check and current != f.source_version,
        title=f.title,
        filters=f.filters,
        measure=f.measure,
        numerator=f.numerator,
        denominator=f.denominator,
        share=_share(f.numerator, f.denominator),
        period_label=f.period_label,
        interpretation=f.interpretation,
        uncertainty=f.uncertainty,
        proposed_follow_up=f.proposed_follow_up,
        reviewer_role=f.reviewer_role,
        verification_method=f.verification_method,
        created_by=names.user(f.created_by_id),
        created_at=f.created_at,
        updated_at=f.updated_at,
    )


def _visible(ctx: Ctx) -> Select[Any]:
    return select(Finding).where(Finding.workspace_id == ctx.ws_id)


def _get(ctx: Ctx, finding_id: uuid.UUID, lock: bool = False) -> Finding:
    q = _visible(ctx).where(Finding.id == finding_id)
    if lock:
        q = q.with_for_update()
    row: Finding | None = ctx.db.scalar(q)
    if row is None:
        raise not_found("Finding")
    return row


def list_findings(ctx: Ctx, include_superseded: bool = False) -> list[FindingOut]:
    require_read(ctx)
    q = _visible(ctx).order_by(Finding.reference.desc(), Finding.version.desc())
    if not include_superseded:
        q = q.where(Finding.status == "proposed")
    names = Names(ctx)
    return [to_out(ctx, f, names, f.status == "proposed") for f in ctx.db.scalars(q.limit(200))]


def latest_findings(ctx: Ctx, source_type: str | None = None) -> list[Finding]:
    q = _visible(ctx).where(Finding.status == "proposed").order_by(Finding.reference)
    if source_type:
        q = q.where(Finding.source_type == source_type)
    return list(ctx.db.scalars(q.limit(200)))


def detail(ctx: Ctx, finding_id: uuid.UUID) -> FindingDetail:
    require_read(ctx)
    f = _get(ctx, finding_id)
    names = Names(ctx)
    versions = list(
        ctx.db.scalars(
            _visible(ctx).where(Finding.reference == f.reference).order_by(Finding.version.desc())
        )
    )
    base = to_out(ctx, f, names, f.status == "proposed")
    return FindingDetail(
        **base.model_dump(),
        snapshot=f.snapshot,
        versions=[to_out(ctx, v, names, v.status == "proposed", check=False) for v in versions],
    )


# ----------------------------------------------------------------- write


def _clean(text: str) -> str:
    return text.strip()


def create(ctx: Ctx, data: FindingCreate) -> Finding:
    require_write(ctx)
    if data.source_type == "research":
        if data.site_id or data.from_ or data.to:
            raise invalid("source_type", "Research findings take dataset filters only")
        filters: dict[str, Any] = {
            "dataset": data.dataset,
            "periods": data.periods,
            "categories": data.categories,
        }
    else:
        if data.dataset or data.periods or data.categories:
            raise invalid("source_type", "Demo findings take site and date filters only")
        filters = {
            "site_id": str(data.site_id) if data.site_id else None,
            "from": data.from_.isoformat() if data.from_ else None,
            "to": data.to.isoformat() if data.to else None,
        }
    ev = evidence_for(ctx, data.source_type, filters)
    if ev["numerator"] is None:
        raise conflict("no_evidence", "There are no recorded values in this selection to save")
    consume_quota(ctx)
    answer = ev["answer"]
    title = _clean(data.title) or (
        f"{ev['category']}: {ev['numerator']} of {ev['denominator']} ({ev['period_label']})"
    )
    f = Finding(
        id=uuid.uuid4(),
        workspace_id=ctx.ws_id,
        reference=next_reference(ctx.db, ctx.ws_id, "FND"),
        version=1,
        revision=1,
        status="proposed",
        source_type=data.source_type,
        source_key=ev["source_key"],
        source_version=ev["source_version"],
        source_label=ev["source_label"][:240],
        title=title[:160],
        filters=ev["filters"],
        measure=ev["measure"],
        numerator=ev["numerator"],
        denominator=ev["denominator"],
        period_label=ev["period_label"],
        interpretation=_clean(data.interpretation) or answer["headline"],
        uncertainty=_clean(data.uncertainty) or " ".join(answer["uncertainty"][:3]),
        proposed_follow_up=_clean(data.proposed_follow_up) or answer["next_checks"][0],
        reviewer_role=_clean(data.reviewer_role) or "HSE coordinator",
        verification_method=_clean(data.verification_method) or DEFAULT_VERIFICATION,
        snapshot=jsonable_encoder(ev["snapshot"]),
        created_by_id=ctx.user.id,
        created_at=ctx.now,
        updated_at=ctx.now,
    )
    ctx.db.add(f)
    ctx.db.flush()
    audit(
        ctx,
        "finding",
        f.id,
        "created",
        after={"reference": f.reference, "source": f.source_key, "version": 1},
    )
    return f


EDITABLE = (
    "title",
    "interpretation",
    "uncertainty",
    "proposed_follow_up",
    "reviewer_role",
    "verification_method",
)


def patch(ctx: Ctx, finding_id: uuid.UUID, data: FindingPatch) -> Finding:
    require_write(ctx)
    f = _get(ctx, finding_id, lock=True)
    if f.status != "proposed":
        raise conflict("superseded", "Edit the latest version of this finding")
    if f.revision != data.expected_revision:
        raise ApiError(409, "version_conflict", "This finding changed. Reload and try again.")
    changes = {
        k: _clean(v) for k in EDITABLE if (v := getattr(data, k)) is not None and v != getattr(f, k)
    }
    if not changes:
        return f
    before = {k: getattr(f, k) for k in changes}
    for k, v in changes.items():
        setattr(f, k, v)
    f.revision += 1
    f.updated_at = ctx.now
    audit(ctx, "finding", f.id, "updated", before=before, after=changes)
    return f


def refresh(ctx: Ctx, finding_id: uuid.UUID, expected_revision: int) -> Finding:
    """Recompute with the saved filters against the current source, as a new version."""
    require_write(ctx)
    old = _get(ctx, finding_id, lock=True)
    if old.status != "proposed":
        raise conflict("superseded", "Refresh the latest version of this finding")
    if old.revision != expected_revision:
        raise ApiError(409, "version_conflict", "This finding changed. Reload and try again.")
    ev = evidence_for(ctx, old.source_type, old.filters)
    if ev["numerator"] is None:
        raise conflict("no_evidence", "The saved selection no longer has recorded values")
    consume_quota(ctx)
    old.status = "superseded"
    old.superseded_at = ctx.now
    old.updated_at = ctx.now
    ctx.db.flush()
    new = Finding(
        id=uuid.uuid4(),
        workspace_id=ctx.ws_id,
        reference=old.reference,
        version=old.version + 1,
        revision=1,
        supersedes_id=old.id,
        status="proposed",
        source_type=old.source_type,
        source_key=ev["source_key"],
        source_version=ev["source_version"],
        source_label=ev["source_label"][:240],
        title=old.title,
        filters=old.filters,
        measure=ev["measure"],
        numerator=ev["numerator"],
        denominator=ev["denominator"],
        period_label=ev["period_label"],
        interpretation=ev["answer"]["headline"],
        uncertainty=" ".join(ev["answer"]["uncertainty"][:3]),
        proposed_follow_up=old.proposed_follow_up,
        reviewer_role=old.reviewer_role,
        verification_method=old.verification_method,
        snapshot=jsonable_encoder(ev["snapshot"]),
        created_by_id=ctx.user.id,
        created_at=ctx.now,
        updated_at=ctx.now,
    )
    ctx.db.add(new)
    ctx.db.flush()
    audit(
        ctx,
        "finding",
        new.id,
        "refreshed",
        before={"version": old.version, "source_version": old.source_version},
        after={"version": new.version, "source_version": new.source_version},
    )
    return new
