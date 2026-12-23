"""Research data: import contract, quality checks, metrics and the read-only API.

Fixtures from the acceptance criteria: counts 12 and 8 with a published subtotal of 20 give
20 observations and a 60% first-category share; a suppressed value stays unknown; periods the
publisher treats as incomparable show no percentage change.
"""

from __future__ import annotations

from typing import Any

import pytest

from app.research import catalog
from app.research.contract import ContractError, parse_snapshot, validate
from app.research.summary import SelectionError, select, summarize

HEADER = "period,category_code,category_label,row_type,value,unit\n"
UNIT = "claims"


def _meta(**extra: Any) -> dict[str, Any]:
    meta: dict[str, Any] = {
        "key": "fixture",
        "title": "Fixture",
        "unit": UNIT,
        "periods": ["2023", "2024"],
        "suppression_markers": ["x", ".."],
        "category_labels": {"a": "Falls", "b": "Struck by"},
        "comparability": {"2023": "g1", "2024": "g1"},
        "series": [{"id": "s", "label": "Fixture", "periods": ["2023", "2024"]}],
        "limits": ["Fixture limit."],
        "publisher": "Test",
        "geography": "Nowhere",
        "industry": "Construction",
        "retrieved": "2026-12-22",
        "licence": {"name": "Test"},
        "inclusion_criteria": "All",
    }
    meta.update(extra)
    return meta


def _ds(lines: list[str], **meta: Any):  # type: ignore[no-untyped-def]
    text = HEADER + "".join(line + "\n" for line in lines)
    return validate("fixture", _meta(**meta), parse_snapshot(text), "v1")


def test_subtotal_is_not_double_counted_and_share_is_sixty_percent():
    ds = _ds(
        [
            f"2024,a,Falls,component,12,{UNIT}",
            f"2024,b,Struck by,component,8,{UNIT}",
            f"2024,ab,Falls and struck by,subtotal,20,{UNIT}",
            f"2024,total,Total,total,20,{UNIT}",
        ]
    )
    s = summarize(ds, select(ds, ["2024"], None))
    assert s["observations"] == 20
    first = s["categories"][0]
    assert (first["count"], first["denominator"], first["share"]) == (12, 20, 60.0)
    assert ds.quality.raw_rows == 4
    assert ds.quality.retained_rows == 2
    assert {e.reason.split(";")[0] for e in ds.quality.excluded} == {
        "published subtotal",
        "published total",
    }
    [recon] = [r for r in ds.quality.reconciliation if r.period == "2024"]
    assert (recon.components_known, recon.published_total, recon.status) == (20, 20, "matches")


def test_suppressed_value_stays_unknown_never_zero():
    ds = _ds(
        [
            f"2024,a,Falls,component,12,{UNIT}",
            f"2024,b,Struck by,component,x,{UNIT}",
            f"2024,total,Total,total,30,{UNIT}",
        ]
    )
    s = summarize(ds, select(ds, ["2024"], None))
    falls, struck = s["categories"]
    assert struck["count"] is None
    assert struck["share"] is None
    assert struck["unknown_cells"] == 1
    assert s["unknown_cells"] == 1
    assert s["observations"] == 12  # known values only, stated as such
    assert falls["share"] == 100.0 and falls["denominator"] == 12
    [recon] = [r for r in ds.quality.reconciliation if r.period == "2024"]
    assert recon.status == "incomplete" and recon.difference is None
    assert any("suppressed" in u for u in s["answer"]["uncertainty"])


def test_incomparable_periods_show_no_percentage_change():
    rows = [
        f"2023,a,Falls,component,10,{UNIT}",
        f"2023,b,Struck by,component,5,{UNIT}",
        f"2024,a,Falls,component,15,{UNIT}",
        f"2024,b,Struck by,component,5,{UNIT}",
    ]
    same = _ds(rows)
    changes = {c["code"]: c for c in summarize(same, select(same, None, None))["comparisons"]}
    assert changes["a"]["change_pct"] == 50.0 and changes["a"]["comparable"]
    assert changes["b"]["change_pct"] == 0.0

    split = _ds(
        rows,
        comparability={"2023": "report-2023", "2024": "report-2024"},
        series=[{"id": "s", "label": "Overviews", "periods": ["2023", "2024"]}],
    )
    s = summarize(split, select(split, None, None))
    for c in s["comparisons"]:
        assert c["change_pct"] is None
        assert not c["comparable"]
        assert c["reason"].startswith("Different reports")


def test_validation_logs_duplicates_units_periods_and_bad_values():
    ds = _ds(
        [
            f"2024,a,Falls,component,12,{UNIT}",
            f"2024,a,Falls,component,13,{UNIT}",
            f"2024,b,Struck by,component,8,hours",
            f"2019,b,Struck by,component,8,{UNIT}",
            f"2023,b,Struck by,component,=1+1,{UNIT}",
            f"2023,a,Falls,component,\"1,204\",{UNIT}",
        ]
    )
    reasons = [e.reason for e in ds.quality.excluded]
    assert ds.quality.raw_rows == 6
    assert ds.quality.retained_rows == 2
    assert len(ds.quality.duplicates) == 1
    assert any(r.startswith("unit") for r in reasons)
    assert any(r.startswith("period outside") for r in reasons)
    assert any("not a whole number" in r for r in reasons)
    assert [r.value for r in ds.rows if r.period == "2023"] == [1204]


def test_snapshot_must_follow_the_contract():
    with pytest.raises(ContractError):
        parse_snapshot("year,cat,value\n2024,a,1\n")


def test_empty_and_invalid_selections():
    ds = _ds([f"2024,a,Falls,component,12,{UNIT}", f"2024,b,Struck by,component,8,{UNIT}"])
    empty = summarize(ds, select(ds, ["2024"], []))
    assert empty["observations"] == 0
    assert empty["categories"] == []
    assert empty["answer"]["status"] == "insufficient"
    with pytest.raises(SelectionError):
        select(ds, ["1999"], None)
    with pytest.raises(SelectionError):
        select(ds, None, ["nope"])


def test_bundled_alberta_dataset_reconciles_with_published_totals():
    ds = catalog.get("ab-construction-fatalities-by-type")
    assert ds.classification == "public"
    assert ds.quality.raw_rows == 32
    assert ds.quality.retained_rows == 24
    assert {r.status for r in ds.quality.reconciliation} == {"matches"}
    assert ds.meta["licence"]["redistribution"] == "permitted"
    sub = catalog.get("ab-construction-fatalities-by-subsector")
    assert {r.status for r in sub.quality.reconciliation} == {"matches"}
    assert sum(r.value or 0 for r in sub.rows) == 254


def test_research_answer_from_the_real_numbers():
    ds = catalog.get("ab-construction-fatalities-by-type")
    s = summarize(ds, select(ds, None, None))  # default: 2022-2024 overviews
    assert s["selection"]["periods"] == ["2022", "2023", "2024"]
    assert s["observations"] == 33 + 42 + 62
    top = s["answer"]["finding"]
    assert (top["category"], top["numerator"], top["denominator"]) == (
        "occupational_disease_illness",
        93,
        137,
    )
    assert top["share"] == 67.9
    # Separate annual reports: never a percentage change between them.
    assert all(c["change_pct"] is None for c in s["comparisons"])
    # The 2006-2010 report is one comparable series.
    old = summarize(ds, select(ds, ["2006", "2007", "2008", "2009", "2010"], None))
    od = next(c for c in old["comparisons"] if c["code"] == "occupational_disease_illness")
    assert (od["from_value"], od["to_value"], od["change_pct"]) == (23, 38, 65.2)
    assert old["answer"]["finding"]["numerator"] == 131
    assert old["answer"]["finding"]["denominator"] == 254


def test_series_with_different_bases_cannot_be_mixed():
    ds = catalog.get("ab-construction-fatalities-by-type")
    with pytest.raises(SelectionError):
        select(ds, ["2010", "2022"], None)


def test_research_api(visitor):
    datasets = visitor.ok("get", "/research/datasets")
    assert [d["key"] for d in datasets][0] == "ab-construction-fatalities-by-type"
    assert datasets[0]["licence"]["attribution"].startswith("Contains information licensed")
    s = visitor.ok("get", "/research/summary")
    assert s["answer"]["status"] == "supported"
    r = visitor.get("/research/summary?periods=2010,2022")
    assert r.status_code == 422
    r = visitor.get("/research/summary?categories=unknown")
    assert r.status_code == 422
    empty = visitor.ok("get", "/research/summary?categories=")
    assert empty["observations"] == 0
    assert visitor.get("/research/summary?dataset=nope").status_code == 404


def test_research_requires_an_analytics_role(visitor):
    visitor.act_as("wrk1")
    assert visitor.get("/research/summary").status_code == 403
