"""Import contract and validation for read-only research datasets.

A research dataset is a small snapshot of published aggregate statistics. It is never mixed
with the fictional demo records. Every dataset is a pair of files:

* ``snapshot.csv``: one row per published cell, with the columns in ``SNAPSHOT_COLUMNS``.
  ``row_type`` is ``component`` (a category count), ``subtotal`` (a published sum of some
  components) or ``total`` (the published total for the period). ``value`` is the text as
  published, so suppression markers survive the import.
* ``provenance.json``: publisher, URLs, retrieval date, licence, definitions, display labels,
  suppression markers and which periods are comparable.

Validation keeps component rows only. Subtotal and total rows are used for reconciliation
and never counted as observations, so totals and components are not double-counted.
Suppressed cells stay unknown (``None``); they are never read as zero.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SNAPSHOT_COLUMNS = (
    "period",
    "category_code",
    "category_label",
    "row_type",
    "value",
    "unit",
)
ROW_TYPES = ("component", "subtotal", "total")
_NUMBER = re.compile(r"^\d{1,3}(,\d{3})*$|^\d+$")


class ContractError(ValueError):
    """The snapshot does not follow the import contract."""


@dataclass(frozen=True)
class SourceRow:
    line: int  # line number in snapshot.csv (header is line 1)
    period: str
    category_code: str
    category_label: str
    row_type: str
    value: str
    unit: str


@dataclass(frozen=True)
class CleanRow:
    line: int
    period: str
    category_code: str
    original_label: str
    display_label: str
    value: int | None  # None = suppressed or not published: unknown, never zero
    flags: tuple[str, ...] = ()


@dataclass(frozen=True)
class Exclusion:
    line: int
    period: str
    category_code: str
    row_type: str
    reason: str


@dataclass(frozen=True)
class Reconciliation:
    period: str
    components_known: int
    unknown_components: int
    published_total: int | None
    difference: int | None
    status: str  # matches | differs | incomplete | no_total


@dataclass
class Quality:
    raw_rows: int
    retained_rows: int
    excluded: list[Exclusion]
    suppressed: list[CleanRow]
    duplicates: list[Exclusion]
    reconciliation: list[Reconciliation]

    def as_dict(self) -> dict[str, Any]:
        return {
            "raw_rows": self.raw_rows,
            "retained_rows": self.retained_rows,
            "excluded_rows": len(self.excluded),
            "subtotal_rows": sum(1 for e in self.excluded if e.row_type != "component"),
            "suppressed_cells": len(self.suppressed),
            "duplicate_keys": len(self.duplicates),
            "excluded": [e.__dict__ for e in self.excluded],
            "suppressed": [
                {"line": r.line, "period": r.period, "category": r.display_label}
                for r in self.suppressed
            ],
            "reconciliation": [r.__dict__ for r in self.reconciliation],
        }


@dataclass
class Dataset:
    key: str
    meta: dict[str, Any]
    version: str
    source_rows: list[SourceRow]
    rows: list[CleanRow]
    quality: Quality
    periods: list[str]
    categories: list[tuple[str, str]]  # (code, display label), in published order
    comparability: dict[str, str] = field(default_factory=dict)

    @property
    def classification(self) -> str:
        return str(self.meta.get("classification", "public"))


def parse_snapshot(text: str) -> list[SourceRow]:
    reader = csv.DictReader(io.StringIO(text))
    if tuple(reader.fieldnames or ()) != SNAPSHOT_COLUMNS:
        raise ContractError(f"snapshot columns must be exactly {', '.join(SNAPSHOT_COLUMNS)}")
    rows = []
    for n, rec in enumerate(reader, start=2):
        rows.append(
            SourceRow(
                line=n,
                period=(rec["period"] or "").strip(),
                category_code=(rec["category_code"] or "").strip(),
                category_label=(rec["category_label"] or "").strip(),
                row_type=(rec["row_type"] or "").strip(),
                value=(rec["value"] or "").strip(),
                unit=(rec["unit"] or "").strip(),
            )
        )
    return rows


def _parse_value(raw: str, markers: list[str]) -> tuple[int | None, str | None]:
    """Return (value, problem). Suppression markers give (None, None)."""
    if raw in markers or raw == "":
        return None, None
    if _NUMBER.match(raw):
        return int(raw.replace(",", "")), None
    return None, f"value '{raw[:20]}' is not a whole number or a declared suppression marker"


def validate(key: str, meta: dict[str, Any], source_rows: list[SourceRow], version: str) -> Dataset:
    unit = meta["unit"]
    periods = [str(p) for p in meta["periods"]]
    markers = [str(m) for m in meta.get("suppression_markers", [])]
    labels: dict[str, str] = meta.get("category_labels", {})

    excluded: list[Exclusion] = []
    duplicates: list[Exclusion] = []
    seen: set[tuple[str, str, str]] = set()
    kept: list[CleanRow] = []
    totals: dict[str, int | None] = {}

    def drop(r: SourceRow, reason: str, dup: bool = False) -> None:
        e = Exclusion(r.line, r.period, r.category_code, r.row_type, reason)
        excluded.append(e)
        if dup:
            duplicates.append(e)

    for r in source_rows:
        if r.row_type not in ROW_TYPES:
            drop(r, f"unknown row type '{r.row_type[:20]}'")
            continue
        if r.unit != unit:
            drop(r, f"unit '{r.unit[:40]}' differs from the dataset unit")
            continue
        if r.period not in periods:
            drop(r, "period outside the declared coverage")
            continue
        dup_key = (r.period, r.category_code, r.row_type)
        if dup_key in seen:
            drop(r, "duplicate key (period, category, row type); first occurrence kept", True)
            continue
        seen.add(dup_key)
        value, problem = _parse_value(r.value, markers)
        if problem:
            drop(r, problem)
            continue
        if r.row_type == "total":
            totals[r.period] = value
            drop(r, "published total; used for reconciliation, not counted")
            continue
        if r.row_type == "subtotal":
            drop(r, "published subtotal; components are counted instead")
            continue
        kept.append(
            CleanRow(
                line=r.line,
                period=r.period,
                category_code=r.category_code,
                original_label=r.category_label,
                display_label=labels.get(r.category_code, r.category_label),
                value=value,
                flags=("suppressed",) if value is None else (),
            )
        )

    reconciliation = []
    for p in periods:
        comps = [r for r in kept if r.period == p]
        known = sum(r.value for r in comps if r.value is not None)
        unknown = sum(1 for r in comps if r.value is None)
        total = totals.get(p)
        if p not in totals:
            status, diff = "no_total", None
        elif total is None or unknown:
            status, diff = "incomplete", None
        else:
            diff = known - total
            status = "matches" if diff == 0 else "differs"
        reconciliation.append(Reconciliation(p, known, unknown, total, diff, status))

    categories: list[tuple[str, str]] = []
    for c in kept:
        if (c.category_code, c.display_label) not in categories:
            categories.append((c.category_code, c.display_label))

    return Dataset(
        key=key,
        meta=meta,
        version=version,
        source_rows=source_rows,
        rows=kept,
        quality=Quality(
            raw_rows=len(source_rows),
            retained_rows=len(kept),
            excluded=excluded,
            suppressed=[r for r in kept if r.value is None],
            duplicates=duplicates,
            reconciliation=reconciliation,
        ),
        periods=[p for p in periods if any(r.period == p for r in kept)],
        categories=categories,
        comparability={str(k): str(v) for k, v in meta.get("comparability", {}).items()},
    )


def load(directory: Path) -> Dataset:
    snapshot = (directory / "snapshot.csv").read_bytes()
    meta = json.loads((directory / "provenance.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256(snapshot).hexdigest()[:12]
    version = f"{meta.get('file_version', 'snapshot')}+{digest}"
    return validate(meta["key"], meta, parse_snapshot(snapshot.decode("utf-8")), version)
