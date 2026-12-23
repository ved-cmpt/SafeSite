"""Research metrics: counts, shares with explicit denominators and comparable changes.

These functions are the single source for the Research view, the workbook and the report.
Rules: suppressed cells stay unknown; shares use known counts with the denominator shown;
percentage change only between periods the publisher treats as comparable; no rates (no
exposure data), no causal claims and no risk ranking from frequency alone.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.research.contract import CleanRow, Dataset


class SelectionError(ValueError):
    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field


@dataclass(frozen=True)
class Selection:
    periods: tuple[str, ...]
    categories: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {"periods": list(self.periods), "categories": list(self.categories)}


def series_of(ds: Dataset, period: str) -> dict[str, Any] | None:
    for s in ds.meta.get("series", []):
        if period in s["periods"]:
            return dict(s)
    return None


def default_selection(ds: Dataset) -> Selection:
    """The most recent series and every category."""
    series = ds.meta.get("series") or [{"periods": ds.periods}]
    latest = [p for p in series[-1]["periods"] if p in ds.periods]
    return Selection(tuple(latest), tuple(c for c, _ in ds.categories))


def select(ds: Dataset, periods: list[str] | None, categories: list[str] | None) -> Selection:
    """Validate a selection. Periods must come from one series (one counting basis)."""
    base = default_selection(ds)
    if periods is None:
        chosen_p = base.periods
    else:
        chosen_p = tuple(p for p in ds.periods if p in set(periods))
    if periods is not None and len(chosen_p) != len(set(periods)):
        raise SelectionError("periods", "Unknown period for this dataset")
    series_ids = {s["id"] for p in chosen_p if (s := series_of(ds, p))}
    if len(series_ids) > 1:
        raise SelectionError(
            "periods",
            "Choose periods from one series: the series count fatalities on different bases",
        )
    codes = [c for c, _ in ds.categories]
    if categories is None:
        chosen_c = tuple(codes)
    else:
        unknown = set(categories) - set(codes)
        if unknown:
            raise SelectionError("categories", "Unknown category for this dataset")
        chosen_c = tuple(c for c in codes if c in set(categories))
    return Selection(chosen_p, chosen_c)


def share(numerator: int | None, denominator: int) -> float | None:
    if numerator is None or denominator <= 0:
        return None
    return round(100 * numerator / denominator, 1)


def comparable(ds: Dataset, a: str, b: str) -> tuple[bool, str]:
    ga, gb = ds.comparability.get(a), ds.comparability.get(b)
    if ga is None or gb is None or ga != gb:
        return False, (
            "Different reports or counting bases; the publisher says they are not comparable"
        )
    return True, ""


def summarize(ds: Dataset, sel: Selection) -> dict[str, Any]:
    rows: list[CleanRow] = [
        r for r in ds.rows if r.period in sel.periods and r.category_code in sel.categories
    ]
    labels = dict(ds.categories)
    known_total = sum(r.value for r in rows if r.value is not None)
    unknown_cells = sum(1 for r in rows if r.value is None)

    categories: list[dict[str, Any]] = []
    for code in sel.categories:
        cells = [r for r in rows if r.category_code == code]
        known = [r.value for r in cells if r.value is not None]
        count = sum(known) if known else (0 if cells else None)
        unknown = sum(1 for r in cells if r.value is None)
        categories.append(
            {
                "code": code,
                "label": labels[code],
                "count": count if not (unknown and not known) else None,
                "unknown_cells": unknown,
                "complete": unknown == 0,
                "share": share(count, known_total) if not (unknown and not known) else None,
                "denominator": known_total,
                "note": ds.meta.get("category_notes", {}).get(code, ""),
            }
        )

    by_period: list[dict[str, Any]] = []
    recon = {r.period: r for r in ds.quality.reconciliation}
    for p in sel.periods:
        pcells: dict[str, int | None] = {r.category_code: r.value for r in rows if r.period == p}
        pknown = sum(v for v in pcells.values() if v is not None)
        rc = recon.get(p)
        by_period.append(
            {
                "period": p,
                "values": {c: pcells.get(c) for c in sel.categories},
                "known_total": pknown,
                "unknown_cells": sum(1 for v in pcells.values() if v is None),
                "published_total": rc.published_total if rc else None,
                "all_categories_selected": len(sel.categories) == len(ds.categories),
                "series": (series_of(ds, p) or {}).get("id"),
            }
        )

    comparisons: list[dict[str, Any]] = []
    if len(sel.periods) >= 2:
        first, last = sel.periods[0], sel.periods[-1]
        ok, reason = comparable(ds, first, last)
        for c in categories:
            a = next((x["values"][c["code"]] for x in by_period if x["period"] == first), None)
            b = next((x["values"][c["code"]] for x in by_period if x["period"] == last), None)
            change: float | None = None
            why = reason
            if ok:
                if a is None or b is None:
                    why = "A value is suppressed or missing"
                elif a == 0:
                    why = "Starting value is zero"
                else:
                    change = round(100 * (b - a) / a, 1)
            comparisons.append(
                {
                    "code": c["code"],
                    "label": c["label"],
                    "from_period": first,
                    "to_period": last,
                    "from_value": a,
                    "to_value": b,
                    "change_pct": change,
                    "comparable": ok and change is not None,
                    "reason": why,
                }
            )

    return {
        "dataset": dataset_info(ds),
        "selection": sel.as_dict(),
        "series": series_of(ds, sel.periods[0]) if sel.periods else None,
        "observations": known_total,
        "unknown_cells": unknown_cells,
        "categories": categories,
        "by_period": by_period,
        "comparisons": comparisons,
        "rows": [
            {
                "line": r.line,
                "period": r.period,
                "category": r.category_code,
                "label": r.display_label,
                "original_label": r.original_label,
                "value": r.value,
                "flags": list(r.flags),
            }
            for r in rows
        ],
        "answer": answer(ds, sel, categories, by_period, comparisons, known_total, unknown_cells),
    }


SOURCE_FIELDS = ("title", "landing_url", "file_url", "tables", "catalogue_date_modified", "sha256")


def dataset_info(ds: Dataset) -> dict[str, Any]:
    m = ds.meta
    return {
        "key": ds.key,
        "title": m["title"],
        "classification": ds.classification,
        "dimension": m.get("dimension", "Category"),
        "publisher": m["publisher"],
        "geography": m["geography"],
        "industry": m["industry"],
        "unit": m["unit"],
        "version": ds.version,
        "retrieved": m["retrieved"],
        "licence": m["licence"],
        "inclusion_criteria": m["inclusion_criteria"],
        "limits": m["limits"],
        "exposure_data": m.get("exposure_data", ""),
        "series": m.get("series", []),
        "periods": ds.periods,
        "categories": [{"code": c, "label": lbl} for c, lbl in ds.categories],
        "source_files": [{k: f[k] for k in SOURCE_FIELDS} for f in m.get("source_files", [])],
        "quality": ds.quality.as_dict(),
    }


def _fmt_periods(periods: tuple[str, ...]) -> str:
    if not periods:
        return "no period"
    return periods[0] if len(periods) == 1 else f"{periods[0]}–{periods[-1]}"


def answer(
    ds: Dataset,
    sel: Selection,
    categories: list[dict[str, Any]],
    by_period: list[dict[str, Any]],
    comparisons: list[dict[str, Any]],
    known_total: int,
    unknown_cells: int,
) -> dict[str, Any]:
    """Plain-language answer to the research question, generated from the selected values.

    Which recorded category merits a closer review, and what missing information could change
    that decision? Frequency points to where to look first; it is not a risk ranking.
    """
    unit = ds.meta["unit"][0].lower() + ds.meta["unit"][1:]
    span = _fmt_periods(sel.periods)
    gaps = [
        "No exposure data (hours worked) by category, so these are counts, not rates.",
        *[lim for lim in ds.meta["limits"] if "exposure" not in lim.lower()][:3],
    ]
    if not sel.periods or not sel.categories or known_total == 0:
        return {
            "status": "insufficient",
            "headline": "No recorded values in this selection.",
            "finding": None,
            "evidence": [],
            "uncertainty": ["Select at least one period and one category with recorded values."],
            "next_checks": ["Widen the selection to include every category in one series."],
        }
    ranked = sorted(
        [c for c in categories if c["count"] is not None], key=lambda c: (-c["count"], c["label"])
    )
    top = ranked[0]
    second = ranked[1] if len(ranked) > 1 else None
    leads_every_period = all(
        p["values"].get(top["code"]) is not None
        and all((v is None or v <= p["values"][top["code"]]) for v in p["values"].values())
        for p in by_period
    )
    evidence = [
        f"{top['label']}: {top['count']} of {known_total} {unit} in {span} "
        f"({top['share']}%), the largest recorded share in the selection."
    ]
    if second:
        evidence.append(
            f"Next: {second['label']} with {second['count']} of {known_total} ({second['share']}%)."
        )
    if len(by_period) > 1:
        led = "led in every selected period" if leads_every_period else "did not lead every period"
        per_period = ", ".join(
            f"{p['period']}: {p['values'].get(top['code'])} of {p['known_total']}"
            for p in by_period
        )
        evidence.append(f"{top['label']} {led} ({per_period}).")
    # The same category in the other series, if any (reported separately, never added).
    other = []
    for s in ds.meta.get("series", []):
        if sel.periods and sel.periods[0] in s["periods"]:
            continue
        rows = [r for r in ds.rows if r.period in s["periods"]]
        tot = sum(r.value for r in rows if r.value is not None)
        mine = sum(r.value for r in rows if r.category_code == top["code"] and r.value is not None)
        if tot:
            other.append(
                f"In the separately counted {s['label']} series, {top['label'].lower()} was "
                f"{mine} of {tot} ({share(mine, tot)}%). Shown for consistency only; "
                "never added or compared."
            )
    evidence += other
    uncertainty = list(gaps)
    if unknown_cells:
        uncertainty.insert(
            0, f"{unknown_cells} suppressed cell(s) are unknown; shares use known counts only."
        )
    if len(sel.categories) < len(ds.categories):
        uncertainty.insert(
            0, "Not every category is selected, so shares are of the selected categories only."
        )
    not_comparable = [c for c in comparisons if not c["comparable"]]
    if comparisons and not_comparable and not_comparable[0]["reason"].startswith("Different"):
        uncertainty.append(
            f"No percentage change is shown between {comparisons[0]['from_period']} and "
            f"{comparisons[0]['to_period']}: {comparisons[0]['reason'].lower()}."
        )
    next_checks = [
        f"Ask the publisher, or check a newer provincial summary, for {top['label'].lower()} by "
        "year of the event and by trade, published in one report so years can be compared.",
        "Find matching exposure data (person-years by trade or sub-sector) before comparing rates.",
    ]
    if top["code"] == "occupational_disease_illness":
        next_checks.insert(
            0,
            "Check which illnesses and exposure periods these claims involve: if most reflect "
            "exposures from earlier decades, current site controls would need a different measure.",
        )
    return {
        "status": "supported",
        "headline": f"{top['label']} merits the closer review first: it is the largest recorded "
        f"share ({top['count']} of {known_total}, {top['share']}%) in {span}.",
        "finding": {
            "category": top["code"],
            "label": top["label"],
            "numerator": top["count"],
            "denominator": known_total,
            "share": top["share"],
            "period": span,
        },
        "evidence": evidence,
        "uncertainty": uncertainty,
        "next_checks": next_checks,
        "caution": "Counts of recorded claims. Not a rate, not a cause and not a ranking of risk.",
    }
