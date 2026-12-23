"""Analysis workbook and findings report downloads (xlsx, docx, pdf).

Registered before the CSV exports so `/exports/analysis-workbook` is not read as a report key.
Files are built in memory for each request and never stored, so nothing outlives the visitor's
workspace. Access, the hourly export limit and an audit entry apply to every download.
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from fastapi.responses import Response

from app.api.deps import CtxDep
from app.api.v1.research import Csv, parse_csv
from app.core.config import get_settings
from app.core.ratelimit import hit
from app.exports import model
from app.services.common import Ctx, audit

router = APIRouter()

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
SourceParam = Annotated[Literal["research", "demo"] | None, Query()]


def _limit(ctx: Ctx) -> None:
    settings = get_settings()
    hit(
        f"exports:{ctx.ws_id}",
        settings.demo_max_exports_per_hour,
        3600,
        f"Export limit reached ({settings.demo_max_exports_per_hour} per hour). Try later.",
    )


def _analysis(
    ctx: Ctx,
    source: str | None,
    dataset: str | None,
    periods: str | None,
    categories: str | None,
    site_id: uuid.UUID | None,
    from_: date | None,
    to: date | None,
    finding_id: uuid.UUID | None,
) -> model.Analysis:
    return model.build(
        ctx,
        source,
        dataset=dataset,
        periods=parse_csv(periods),
        categories=parse_csv(categories),
        site_id=site_id,
        from_=from_,
        to=to,
        finding_id=finding_id,
    )


def _download(
    ctx: Ctx, body: bytes, media: str, name: str, a: model.Analysis, kind: str
) -> Response:
    audit(
        ctx,
        "workspace",
        ctx.ws_id,
        "exported",
        after={"report": kind, "source": a.source, "bytes": len(body), "filters": dict(a.filters)},
    )
    ctx.db.commit()
    return Response(
        content=body,
        media_type=media,
        headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get(
    "/exports/analysis-workbook",
    tags=["exports"],
    responses={200: {"content": {XLSX: {}}}},
)
def analysis_workbook(
    ctx: CtxDep,
    source: SourceParam = None,
    dataset: Annotated[str | None, Query(max_length=80)] = None,
    periods: Csv = None,
    categories: Csv = None,
    site_id: uuid.UUID | None = None,
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: date | None = None,
    finding_id: uuid.UUID | None = None,
) -> Response:
    """SafeSite_Analysis.xlsx for one source: `research` (dataset, periods, categories) or
    `demo` (site, from, to), or the filters of a saved finding. Never both sources."""
    from app.exports import workbook

    a = _analysis(ctx, source, dataset, periods, categories, site_id, from_, to, finding_id)
    _limit(ctx)
    return _download(
        ctx, workbook.render(a), XLSX, "SafeSite_Analysis.xlsx", a, "analysis-workbook"
    )


@router.get(
    "/exports/findings-report",
    tags=["exports"],
    responses={200: {"content": {DOCX: {}, "application/pdf": {}}}},
)
def findings_report(
    ctx: CtxDep,
    format: Literal["docx", "pdf"] = "docx",
    source: SourceParam = None,
    dataset: Annotated[str | None, Query(max_length=80)] = None,
    periods: Csv = None,
    categories: Csv = None,
    site_id: uuid.UUID | None = None,
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: date | None = None,
    finding_id: uuid.UUID | None = None,
) -> Response:
    """Two-page decision report (SafeSite_Findings.docx or .pdf) from the same analysis."""
    from app.exports import report

    a = _analysis(ctx, source, dataset, periods, categories, site_id, from_, to, finding_id)
    _limit(ctx)
    if format == "pdf":
        return _download(
            ctx, report.render_pdf(a), "application/pdf", "SafeSite_Findings.pdf", a, "findings-pdf"
        )
    return _download(ctx, report.render_docx(a), DOCX, "SafeSite_Findings.docx", a, "findings-docx")
