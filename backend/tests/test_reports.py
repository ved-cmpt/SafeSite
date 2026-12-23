"""Dashboard metric definitions, date boundaries and safe CSV exports."""

from __future__ import annotations

import csv
import io
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text

from app.services.reports import safe_cell
from tests.fixtures import FixtureClient, build_fixture_workspace, hazard_payload, today

TZ = ZoneInfo("America/Edmonton")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("=SUM(A1:A9)", "'=SUM(A1:A9)"),
        ("+cmd|' /C calc'!A0", "'+cmd|' /C calc'!A0"),
        ("-2+3", "'-2+3"),
        ("@SUM(1)", "'@SUM(1)"),
        ("\t=1+1", "'\t=1+1"),
        ("\r=1+1", "'\r=1+1"),
        ("  =1+1", "'  =1+1"),
        ("-12.5", "-12.5"),
        ("42", "42"),
        (17, "17"),
        (-3, "-3"),
        ("Normal text - with dash", "Normal text - with dash"),
        (None, ""),
        (True, "yes"),
    ],
)
def test_csv_cells_are_formula_safe(raw, expected):
    assert safe_cell(raw) == expected


@pytest.fixture
def fx(app, db):
    fx = build_fixture_workspace(db)
    fx.clients = {k: FixtureClient(app, db, fx, k) for k in fx.users}
    return fx


def _local(day, hour, minute=0):
    return datetime.combine(day, time(hour, minute), tzinfo=TZ).astimezone(UTC)


def test_date_range_is_inclusive_start_and_exclusive_next_local_midnight(fx, db):
    sup = fx.clients["sup_a"]
    end = today() - timedelta(days=2)
    inside = sup.ok(
        "post",
        "/hazards",
        hazard_payload(
            fx.sites["A"], title="Late on end date", observed_at=_local(end, 23, 50).isoformat()
        ),
        status=201,
    )
    outside = sup.ok(
        "post",
        "/hazards",
        hazard_payload(
            fx.sites["A"],
            title="Just after end date",
            observed_at=_local(end + timedelta(days=1), 0, 5).isoformat(),
        ),
        status=201,
    )
    start_edge = sup.ok(
        "post",
        "/hazards",
        hazard_payload(
            fx.sites["A"],
            title="Start of start date",
            observed_at=_local(end - timedelta(days=1), 0, 0).isoformat(),
        ),
        status=201,
    )
    page = sup.ok("get", f"/hazards?from={end - timedelta(days=1)}&to={end}&page_size=100")
    ids = {h["id"] for h in page["items"]}
    assert inside["id"] in ids and start_edge["id"] in ids
    assert outside["id"] not in ids
    dash = sup.ok("get", f"/dashboard?from={end - timedelta(days=1)}&to={end}")
    assert dash["period"]["hazards_reported"] == 2
    assert dash["filters"]["timezone"] == "America/Edmonton"


def _make_actions(fx, db):
    """Three actions created today: one verified, one open (overdue), one canceled."""
    sup, w, hse = fx.clients["sup_a"], fx.clients["worker_a"], fx.clients["hse_a"]
    h = w.ok("post", "/hazards", hazard_payload(fx.sites["A"]), status=201)
    h = sup.ok(
        "post",
        f"/hazards/{h['id']}/transitions",
        {"action": "start_review", "expected_version": h["version"]},
    )

    def new(title):
        return sup.ok(
            "post",
            "/actions",
            {
                "hazard_id": h["id"],
                "title": title,
                "control_type": "engineering",
                "owner_id": str(fx.users["worker_a"].id),
                "due_date": (today() + timedelta(days=4)).isoformat(),
            },
            status=201,
        )

    a1, a2, a3 = new("Verified action one"), new("Open overdue action"), new("Canceled one")
    a1 = w.ok(
        "post",
        f"/actions/{a1['id']}/transitions",
        {"action": "start", "expected_version": a1["version"]},
    )
    a1 = w.ok(
        "post",
        f"/actions/{a1['id']}/transitions",
        {
            "action": "submit",
            "expected_version": a1["version"],
            "completion_note": "Done and photographed for the record.",
        },
    )
    hse.ok(
        "post",
        f"/actions/{a1['id']}/transitions",
        {"action": "verify", "expected_version": a1["version"]},
    )
    hse.ok(
        "post",
        f"/actions/{a3['id']}/transitions",
        {
            "action": "cancel",
            "expected_version": a3["version"],
            "reason": "Duplicate of another action",
        },
    )
    db.execute(
        text("UPDATE corrective_actions SET due_date = :d WHERE id = :id"),
        {"d": today() - timedelta(days=1), "id": a2["id"]},
    )
    db.commit()
    return h


def test_dashboard_metric_definitions(fx, db):
    _make_actions(fx, db)
    dash = fx.clients["hse_a"].ok("get", "/dashboard")
    rate = dash["period"]["verified_closure_rate"]
    # verified / all non-canceled actions created in the period
    assert rate == {"verified": 1, "denominator": 2, "rate": 50.0, "status": "ok"}
    assert dash["backlog"]["overdue_actions"] == 1
    assert dash["backlog"]["open_actions"] == 1
    assert dash["backlog"]["open_hazards"] == 1
    site_a = next(r for r in dash["overdue_by_site"] if r["site"] == "Fixture site A")
    assert site_a["overdue"] == 1
    assert dash["risk_distribution"]["unassessed"] == 1
    assert sum(b["count"] for b in dash["risk_distribution"]["bands"]) == 0
    assert dash["action_aging"][0] == {"bucket": "0–7 days", "count": 1}
    assert dash["period"]["inspection_pass"]["percentage"] is None  # zero-data state


def test_inspection_pass_percentage_excludes_na(fx):
    hse, sup = fx.clients["hse_a"], fx.clients["sup_a"]
    tpl = hse.ok(
        "post",
        "/inspection-templates",
        {
            "title": "Metric check",
            "items": [
                {"question": "Item one is fine", "category": "General"},
                {"question": "Item two is fine", "category": "General"},
                {"question": "Item three is fine", "category": "General"},
                {"question": "Item four is fine", "category": "General"},
            ],
        },
        status=201,
    )
    ins = sup.ok(
        "post",
        "/inspections",
        {
            "site_id": str(fx.sites["A"].id),
            "template_id": tpl["id"],
            "inspector_id": str(fx.users["sup_a"].id),
            "area": "Yard",
            "scheduled_for": today().isoformat(),
        },
        status=201,
    )
    ins = sup.ok(
        "post",
        f"/inspections/{ins['id']}/transitions",
        {"action": "start", "expected_version": ins["version"]},
    )
    for n, (result, notes) in enumerate(
        [("pass", ""), ("pass", ""), ("fail", "Broken barrier"), ("na", "No crane on site")]
    ):
        ins = sup.ok(
            "put",
            f"/inspections/{ins['id']}/answers/{ins['answers'][n]['item']['id']}",
            {"result": result, "notes": notes},
        )
    sup.ok(
        "post",
        f"/inspections/{ins['id']}/transitions",
        {"action": "submit", "expected_version": ins["version"]},
    )
    dash = hse.ok("get", "/dashboard")
    p = dash["period"]["inspection_pass"]
    assert (p["pass"], p["fail"], p["not_applicable"]) == (2, 1, 1)
    assert p["percentage"] == pytest.approx(66.7)


def test_dashboard_rejects_bad_filters(fx):
    c = fx.clients["hse_a"]
    assert c.get("/dashboard?category=weather").status_code == 422
    assert c.get("/dashboard?from=2026-05-02&to=2026-05-01").status_code == 422
    assert c.get(f"/dashboard?site_id={fx.sites['B'].id}").status_code == 404


def test_export_has_metadata_synthetic_label_and_safe_cells(fx, db):
    sup = fx.clients["sup_a"]
    sup.ok(
        "post",
        "/hazards",
        hazard_payload(fx.sites["A"], title='=HYPERLINK("http://example.invalid")'),
        status=201,
    )
    r = sup.get("/exports/hazards?status=open")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"]
    rows = list(csv.reader(io.StringIO(r.text.lstrip("﻿"))))
    assert "SYNTHETIC DEMO DATA" in rows[0][1]
    assert rows[1] == ["Report", "Hazard register"]
    assert rows[2][0] == "Generated (UTC)"
    assert "status=open" in rows[5][1]
    header_at = next(n for n, row in enumerate(rows) if row and row[0] == "Reference")
    data = rows[header_at + 1 :]
    assert data[0][2].startswith("'=HYPERLINK")


def test_export_row_cap_and_rate_limit(fx, settings_override):
    settings_override(export_row_cap=2, demo_max_exports_per_hour=3)
    sup = fx.clients["sup_a"]
    for _ in range(3):
        sup.ok("post", "/hazards", hazard_payload(fx.sites["A"]), status=201)
    r = sup.get("/exports/hazards")
    assert "2 of 3 (capped at 2)" in r.text
    assert sup.get("/exports/actions").status_code == 200
    assert sup.get("/exports/incidents").status_code == 200
    blocked = sup.get("/exports/inspections")
    assert blocked.status_code == 429


def test_reports_return_rows_and_unknown_report_is_404(fx):
    c = fx.clients["hse_a"]
    rep = c.ok("get", "/reports/actions")
    assert rep["columns"][0] == "Reference" and rep["synthetic_data"] is True
    assert rep["date_basis"] == "Created date"
    assert c.get("/reports/payroll").status_code == 404
