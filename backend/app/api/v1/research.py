"""Research view: read-only public statistics, never mixed with the demo workspace."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Query

from app.api.deps import CtxDep
from app.core.errors import invalid
from app.research import catalog
from app.research.summary import SelectionError, dataset_info, select, summarize
from app.services.dashboard import require_analytics

router = APIRouter()
Csv = Annotated[str | None, Query(max_length=400)]


def parse_csv(value: str | None) -> list[str] | None:
    """Absent means 'default'; present but empty means an explicitly empty selection."""
    if value is None:
        return None
    return [v.strip() for v in value.split(",") if v.strip()][:50]


@router.get("/research/datasets", tags=["research"])
def list_datasets(ctx: CtxDep) -> list[dict[str, Any]]:
    """Datasets with provenance, licence, quality summary and the filters each supports."""
    require_analytics(ctx)
    return [dataset_info(ds) for ds in catalog.datasets().values()]


@router.get("/research/summary", tags=["research"])
def research_summary(
    ctx: CtxDep,
    dataset: Annotated[str | None, Query(max_length=80)] = None,
    periods: Csv = None,
    categories: Csv = None,
) -> dict[str, Any]:
    """Counts, shares with denominators, comparable changes and a generated answer."""
    require_analytics(ctx)
    ds = catalog.get(dataset)
    try:
        sel = select(ds, parse_csv(periods), parse_csv(categories))
    except SelectionError as exc:
        raise invalid(exc.field, str(exc)) from exc
    return summarize(ds, sel)
