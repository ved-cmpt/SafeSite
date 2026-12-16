"""Pagination, sorting and common list filters."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import Select, func, or_, select

from app.core.errors import ApiError
from app.core.timeutil import local_range_utc
from app.services.common import Ctx

MAX_PAGE_SIZE = 100


@dataclass
class ListParams:
    site_id: uuid.UUID | None = None
    status: str | None = None
    q: str | None = None
    from_: date | None = None
    to: date | None = None
    page: int = 1
    page_size: int = 25
    sort: str | None = None
    internal_limit: int | None = None  # reports/exports may read beyond the API page cap

    def statuses(
        self, groups: Mapping[str, tuple[str, ...]], allowed: tuple[str, ...]
    ) -> list[str]:
        if not self.status:
            return []
        out: list[str] = []
        for token in self.status.split(","):
            token = token.strip()
            if token in groups:
                out.extend(groups[token])
            elif token in allowed:
                out.append(token)
            else:
                raise ApiError(422, "validation_error", "Unknown status", {"status": token})
        return out


def apply_text_search(query: Select[Any], q: str | None, *columns: Any) -> Select[Any]:
    if not q:
        return query
    term = q.strip()[:80].replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    if not term:
        return query
    pattern = f"%{term}%"
    return query.where(or_(*(c.ilike(pattern, escape="\\") for c in columns)))


def apply_date_range(ctx: Ctx, query: Select[Any], column: Any, p: ListParams) -> Select[Any]:
    if p.from_ and p.to and p.to < p.from_:
        raise ApiError(
            422, "validation_error", "End date is before start date", {"to": "Before start"}
        )
    if p.from_:
        start, _ = local_range_utc(p.from_, p.from_, ctx.tz)
        query = query.where(column >= start)
    if p.to:
        _, end = local_range_utc(p.to, p.to, ctx.tz)
        query = query.where(column < end)
    return query


def apply_sort(
    query: Select[Any], sort: str | None, options: dict[str, Any], default: str, tiebreak: Any
) -> Select[Any]:
    key = sort or default
    desc = key.startswith("-")
    name = key.lstrip("-")
    if name not in options:
        raise ApiError(422, "validation_error", "Unknown sort field", {"sort": key})
    col = options[name]
    ordered = col.desc().nulls_last() if desc else col.asc().nulls_last()
    return query.order_by(ordered, tiebreak)


def paginate(ctx: Ctx, query: Select[Any], p: ListParams) -> tuple[list[Any], int]:
    cap = p.internal_limit or MAX_PAGE_SIZE
    if p.page < 1 or not 1 <= p.page_size <= cap:
        raise ApiError(422, "validation_error", "Invalid page", {"page_size": "1–100"})
    total = ctx.db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
    rows = list(ctx.db.scalars(query.limit(p.page_size).offset((p.page - 1) * p.page_size)))
    return rows, int(total)
