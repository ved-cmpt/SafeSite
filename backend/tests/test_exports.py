"""Analysis workbook and findings report: same numbers as the app, safe text, two pages."""

from __future__ import annotations

import io
import json
import shutil
import zipfile
from pathlib import Path

import pytest
from openpyxl import load_workbook
from pypdf import PdfReader

from app.core.config import get_settings
from app.exports.report import text_of_docx
from app.research import catalog

SHEETS = [
    "Start Here",
    "Source Data",
    "Clean Data",
    "Quality Checks",
    "Dashboard",
    "Risk Review",
    "Follow-up",
]
WB = "/exports/analysis-workbook"
REPORT = "/exports/findings-report"


def _get(visitor, path: str, status: int = 200) -> bytes:  # type: ignore[no-untyped-def]
    r = visitor.get(path)
    assert r.status_code == status, r.text[:300]
    return r.content


def _tables(ws) -> dict:  # type: ignore[no-untyped-def]
    return {name: ws.tables[name] for name in ws.tables}


def _column(ws, ref: str, header: str) -> list:  # type: ignore[no-untyped-def]
    rows = list(ws[ref])
    names = [c.value for c in rows[0]]
    i = names.index(header)
    return [r[i].value for r in rows[1:]]


def _pdf_text(data: bytes) -> tuple[int, str]:
    reader = PdfReader(io.BytesIO(data))
    return len(reader.pages), "\n".join(p.extract_text() for p in reader.pages)


def test_research_workbook_has_the_seven_sheets_tables_and_server_values(visitor):
    data = _get(visitor, f"{WB}?source=research")
    z = zipfile.ZipFile(io.BytesIO(data))
    assert not any("vbaProject" in n for n in z.namelist())  # no macros
    wb = load_workbook(io.BytesIO(data))
    assert wb.sheetnames == SHEETS
    assert wb.calculation.fullCalcOnLoad is True
    assert wb.properties.creator == "SafeSite"
    assert wb.properties.lastModifiedBy == "SafeSite"
    app_xml = z.read("docProps/app.xml").decode()
    assert "<Application>SafeSite</Application><Company></Company>" in app_xml
    assert "openpyxl" not in app_xml.lower()  # no library name as the application

    summary = visitor.ok("get", "/research/summary")
    dash = wb["Dashboard"]
    cats = _tables(dash)["tblCategories"]
    server = dict(
        zip(
            _column(dash, cats.ref, "Category key"),
            _column(dash, cats.ref, "Server count"),
            strict=True,
        )
    )
    assert server == {c["code"]: c["count"] for c in summary["categories"]}
    counts = _column(dash, cats.ref, "Count")
    assert all(str(f).startswith("=SUMIFS(") for f in counts)
    shares = _column(dash, cats.ref, "Share")
    assert all(str(f).startswith("=IF($C$") for f in shares)
    assert _column(dash, cats.ref, "Server share") == pytest.approx(
        [c["share"] / 100 for c in summary["categories"]]
    )
    assert len(dash._charts) == 2  # category chart and period chart
    assert "2022–2024" in str(dash._charts[0].title.tx.rich.p[0].r[0].t)

    clean = wb["Clean Data"]
    assert clean.freeze_panes == "A6"  # title rows and the header stay visible
    tbl = _tables(clean)["tblClean"]
    selected = [v for v in _column(clean, tbl.ref, "In selection") if v == "Yes"]
    assert len(selected) == 9  # 3 periods x 3 types
    values = _column(clean, tbl.ref, "Value")
    assert all(isinstance(v, int) for v in values)  # typed numbers, not text

    checks = wb["Quality Checks"]
    ct = _tables(checks)["tblChecks"]
    assert all(str(f).startswith("=") for f in _column(checks, ct.ref, "Workbook value"))
    assert set(_tables(checks)) >= {"tblChecks", "tblReconciliation", "tblExclusions"}
    start = wb["Start Here"]
    text = " ".join(str(c.value) for row in start.iter_rows() for c in row if c.value)
    assert "Open Government Licence" in text and "PUBLIC STATISTICS" in text
    assert "Fatality claims accepted by WCB-Alberta" in text
    follow = wb["Follow-up"]
    types = _column(follow, _tables(follow)["tblFollowUp"].ref, "Type")
    assert types and all("Proposed" in t for t in types)  # proposals only for research


def test_a_filter_change_regenerates_every_file_without_stale_values(visitor):
    q = "source=research&periods=2022,2023"
    wb = load_workbook(io.BytesIO(_get(visitor, f"{WB}?{q}")))
    dash = wb["Dashboard"]
    cats = _tables(dash)["tblCategories"]
    assert _column(dash, cats.ref, "Server count") == [2 + 2, 7 + 9, 24 + 31]
    assert "2022–2023" in str(dash._charts[0].title.tx.rich.p[0].r[0].t)
    clean = wb["Clean Data"]
    selected = [
        v for v in _column(clean, _tables(clean)["tblClean"].ref, "In selection") if v == "Yes"
    ]
    assert len(selected) == 6
    docx = text_of_docx(_get(visitor, f"{REPORT}?{q}"))
    assert "55 of 75" in docx and "93 of 137" not in docx
    pages, pdf = _pdf_text(_get(visitor, f"{REPORT}?{q}&format=pdf"))
    assert pages == 2
    assert "55 of 75" in pdf and "93 of 137" not in pdf
    assert "Dashboard, table tblCategories" in pdf


def test_incomparable_periods_show_counts_without_a_change(visitor):
    wb = load_workbook(io.BytesIO(_get(visitor, f"{WB}?source=research")))
    dash = wb["Dashboard"]
    change = _tables(dash)["tblChange"]
    assert set(_column(dash, change.ref, "Change")) == {"Not comparable"}
    wb = load_workbook(io.BytesIO(_get(visitor, f"{WB}?source=research&periods=2006,2010")))
    dash = wb["Dashboard"]
    change = _tables(dash)["tblChange"]
    assert all(str(v).startswith("=IF(") for v in _column(dash, change.ref, "Change"))


def test_empty_selection_explains_the_gap(visitor):
    q = "source=research&categories="
    wb = load_workbook(io.BytesIO(_get(visitor, f"{WB}?{q}")))
    dash = wb["Dashboard"]
    assert "tblCategories" not in dash.tables
    assert dash._charts == []  # no blank chart
    docx = text_of_docx(_get(visitor, f"{REPORT}?{q}"))
    assert "Nothing was recorded in this selection" in docx
    assert "No chart" in docx
    pages, pdf = _pdf_text(_get(visitor, f"{REPORT}?{q}&format=pdf"))
    assert pages == 2
    assert "Occupational disease" not in pdf.split("Limitations")[0]


def test_demo_workbook_matches_the_overview_and_keeps_sources_apart(visitor):
    dash_api = visitor.ok("get", "/dashboard")
    wb = load_workbook(io.BytesIO(_get(visitor, f"{WB}?source=demo")))
    start = wb["Start Here"]
    text = " ".join(str(c.value) for row in start.iter_rows() for c in row if c.value)
    assert "SYNTHETIC DEMO DATA" in text and "WCB-Alberta" not in text
    dash = wb["Dashboard"]
    cats = _tables(dash)["tblCategories"]
    server = dict(
        zip(
            _column(dash, cats.ref, "Category key"),
            _column(dash, cats.ref, "Server count"),
            strict=True,
        )
    )
    assert server == {c["category"]: c["count"] for c in dash_api["hazard_category_totals"]}
    clean = wb["Clean Data"]
    assert (
        len(_column(clean, _tables(clean)["tblClean"].ref, "Key"))
        == dash_api["period"]["hazards_reported"]
    )
    risk = wb["Risk Review"]
    ratings = _tables(risk)["tblRatings"]
    initial = _column(risk, ratings.ref, "Initial")
    residual = _column(risk, ratings.ref, "Residual")
    assert all(
        not (i == "Unassessed" and r == "Unassessed")
        for i, r in zip(initial, residual, strict=True)
    )
    follow = wb["Follow-up"]
    types = set(_column(follow, _tables(follow)["tblFollowUp"].ref, "Type"))
    assert "Verified demo action" in types and "Demo action (fictional)" in types
    assert visitor.get(f"{WB}").status_code == 422  # a source must be chosen
    assert visitor.get(f"{WB}?source=research&from=2026-01-01").status_code == 422
    assert visitor.get(f"{WB}?source=demo&periods=2022").status_code == 422
    pages, pdf = _pdf_text(_get(visitor, f"{REPORT}?source=demo&format=pdf"))
    assert pages == 2 and "Synthetic demo data" in pdf


def test_spreadsheet_text_is_escaped_and_long_titles_survive(visitor):
    nasty = '=HYPERLINK("http://example.invalid","click")'
    visitor.ok(
        "post",
        "/hazards",
        {
            "site_id": visitor.site_id("RSO"),
            "title": nasty,
            "category": "other",
            "location": "+cmd|' /C calc'!A0",
            "description": "Formula-looking text must stay text.",
            "observed_at": visitor.ok("get", "/dashboard")["as_of"],
            "submit": True,
        },
        status=201,
    )
    data = _get(visitor, f"{WB}?source=demo")
    wb = load_workbook(io.BytesIO(data))
    src = wb["Source Data"]
    cells = [c for row in src.iter_rows() for c in row if c.value == nasty]
    assert len(cells) == 1
    assert cells[0].data_type == "s" and cells[0].quotePrefix
    sheet_xml = zipfile.ZipFile(io.BytesIO(data)).read("xl/worksheets/sheet2.xml").decode()
    assert "<f>HYPERLINK" not in sheet_xml


@pytest.fixture
def odd_dataset(tmp_path, monkeypatch):
    """A copy of the data folder with a very long category label and a suppressed cell."""
    copy = tmp_path / "data"
    shutil.copytree(catalog.DATA_DIR, copy)
    folder = copy / "ab-construction-fatalities-by-type"
    meta = json.loads((folder / "provenance.json").read_text(encoding="utf-8"))
    long = "Occupational disease or illness, " + "including a deliberately long label " * 6
    meta["category_labels"]["occupational_disease_illness"] = long.strip()
    meta["suppression_markers"] = ["x"]
    (folder / "provenance.json").write_text(json.dumps(meta), encoding="utf-8")
    snap = folder / "snapshot.csv"
    lines = snap.read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(lines):
        if line.startswith("2024,motor_vehicle"):
            parts = line.split(",")
            parts[-2] = "x"
            lines[i] = ",".join(parts)
    snap.write_text("\n".join(lines) + "\n", encoding="utf-8")
    monkeypatch.setattr(catalog, "DATA_DIR", Path(copy))
    catalog.datasets.cache_clear()
    yield long.strip()
    catalog.datasets.cache_clear()


def test_long_category_names_and_unknown_values(visitor, odd_dataset):
    data = _get(visitor, f"{WB}?source=research")
    wb = load_workbook(io.BytesIO(data))
    dash = wb["Dashboard"]
    cats = _tables(dash)["tblCategories"]
    labels = _column(dash, cats.ref, "Category")
    assert odd_dataset in labels
    periods = _tables(dash)["tblPeriods"]
    assert odd_dataset[:200] in str(next(iter(dash[periods.ref]))[3].value)
    checks = wb["Quality Checks"]
    ct = _tables(checks)["tblChecks"]
    labels = _column(checks, ct.ref, "What is checked")
    server = _column(checks, ct.ref, "Server value")
    assert dict(zip(labels, server, strict=True))["Unknown (suppressed) values in Clean Data"] == 1
    clean = wb["Clean Data"]
    assert None in _column(clean, _tables(clean)["tblClean"].ref, "Value")  # unknown, not zero
    pages, _pdf = _pdf_text(_get(visitor, f"{REPORT}?source=research&format=pdf"))
    assert pages == 2


def test_saved_finding_exports_and_isolation(visitor, new_visitor):
    f = visitor.ok("post", "/findings", {"source_type": "research"}, status=201)
    docx = text_of_docx(_get(visitor, f"{REPORT}?finding_id={f['id']}"))
    assert f"{f['reference']} v1" in docx and "93 of 137" in docx
    wb = load_workbook(io.BytesIO(_get(visitor, f"{WB}?finding_id={f['id']}")))
    follow = wb["Follow-up"]
    ids = _column(follow, _tables(follow)["tblFollowUp"].ref, "ID")
    assert f"{f['reference']} v1" in ids
    other = new_visitor()
    assert other.get(f"{WB}?finding_id={f['id']}").status_code == 404
    assert other.get(f"{REPORT}?finding_id={f['id']}&format=pdf").status_code == 404


def test_workers_cannot_export_and_the_hourly_limit_applies(visitor, monkeypatch):
    visitor.act_as("wrk1")
    assert visitor.get(f"{WB}?source=research").status_code == 403
    assert visitor.get(f"{REPORT}?source=demo").status_code == 403
    visitor.act_as("hse1")
    monkeypatch.setattr(get_settings(), "demo_max_exports_per_hour", 2)
    assert visitor.get(f"{REPORT}?source=research").status_code == 200
    assert visitor.get(f"{REPORT}?source=research&format=pdf").status_code == 200
    assert visitor.get(f"{WB}?source=research").status_code == 429


def test_report_metadata_is_neutral(visitor):
    docx = _get(visitor, f"{REPORT}?source=research")
    z = zipfile.ZipFile(io.BytesIO(docx))
    core = z.read("docProps/core.xml").decode()
    assert "<dc:creator>SafeSite</dc:creator>" in core
    assert "python-docx" not in core
    assert "<Company></Company>" in z.read("docProps/app.xml").decode()
    meta = PdfReader(io.BytesIO(_get(visitor, f"{REPORT}?source=research&format=pdf"))).metadata
    assert meta is not None
    assert meta.author == "SafeSite" and meta.creator == "SafeSite" and meta.producer == "SafeSite"


def test_the_app_never_decodes_images_or_uses_image_math():
    """Keeps the CI audit exception for the Pillow ImageMath advisory true.

    The app only draws a chart onto a new blank image. It must not open images (which could
    come from a visitor) or use ImageMath.
    """
    app_dir = Path(__file__).resolve().parent.parent / "app"
    for path in app_dir.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "ImageMath" not in text, path
        assert "Image.open" not in text, path
