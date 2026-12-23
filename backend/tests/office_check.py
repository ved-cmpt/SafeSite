"""Open the generated Office files in a real engine and check them.

Needs a migrated PostgreSQL database (DATABASE_URL), LibreOffice (`soffice`) and poppler
(`pdftoppm`). CI runs it in the office-files job; locally run it in the office container
(see docs/qa.md). For each variant it:

1. downloads the workbook and both report formats through the API, as a visitor would;
2. recalculates the workbook in LibreOffice and fails on any formula error or any check
   column that is not OK (formulas against server values);
3. renders the Word report to PDF and checks both reports have exactly two pages.

With --portfolio DIR it also writes the example set: the three files for the default research
selection, page images of both report formats and a screenshot of the Dashboard sheet.

    python tests/office_check.py --work /tmp/office [--portfolio ../portfolio/SafeSite]
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run as a script from backend/
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("LOG_LEVEL", "WARNING")
os.environ.setdefault("MAINTENANCE_ENABLED", "false")
os.environ.setdefault("STATIC_DIR", "does-not-exist")
os.environ.setdefault("DEMO_MAX_EXPORTS_PER_HOUR", "1000")
os.environ.setdefault("RATE_LIMIT_SESSIONS_PER_HOUR", "1000")

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pypdf import PdfReader

from app.core.security import CSRF_COOKIE, CSRF_HEADER
from app.main import create_app

VARIANTS: dict[str, str] = {
    "research-default": "source=research",
    "research-2006-2010": "source=research&periods=2006,2007,2008,2009,2010",
    "research-filtered": "source=research&periods=2022,2023",
    "research-empty": "source=research&categories=",
    "demo": "source=demo",
}
CHECK_HEADERS = {"Count check", "Share check", "Check", "Result"}
ACCEPTED = {"OK", "No total", "Unknown"}
ERRORS = ("#REF!", "#NAME?", "#VALUE!", "#DIV/0!", "#N/A", "#NUM!", "#NULL!", "Err:")


def soffice() -> list[str]:
    return os.environ.get("SOFFICE", "soffice").split()


def run(cmd: list[str]) -> None:
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=240, check=False)  # noqa: S603
    if result.returncode != 0:
        raise SystemExit(f"command failed: {' '.join(cmd)}\n{result.stdout}\n{result.stderr}")


def convert(src: Path, target: str, outdir: Path) -> Path:
    outdir.mkdir(parents=True, exist_ok=True)
    run(
        [
            *soffice(),
            "--headless",
            "--norestore",
            "--convert-to",
            target,
            "--outdir",
            str(outdir),
            str(src),
        ]
    )
    out = outdir / (src.stem + "." + target.split(":")[0])
    if not out.exists():
        raise SystemExit(f"LibreOffice did not produce {out}")
    return out


def pages(pdf: Path) -> int:
    return len(PdfReader(str(pdf)).pages)


def check_workbook(path: Path) -> list[str]:
    """Problems found in a recalculated workbook (empty list = all good)."""
    problems: list[str] = []
    wb = load_workbook(path, data_only=True)
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith(ERRORS):
                    problems.append(f"{ws.title}!{cell.coordinate}: {cell.value}")
        for table in ws.tables.values():
            rows = list(ws[table.ref])
            heads = [c.value for c in rows[0]]
            for i, h in enumerate(heads):
                if h in CHECK_HEADERS:
                    for r in rows[1:]:
                        v = r[i].value
                        if v not in ACCEPTED:
                            problems.append(
                                f"{ws.title}!{r[i].coordinate} ({table.name}.{h}) = {v!r}"
                            )
    dash = wb["Dashboard"]
    # The total row under the category table: recalculated count equals the server count.
    if "tblCategories" in dash.tables:
        ref = dash.tables["tblCategories"].ref
        last = int(ref.split(":")[1].lstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZ"))
        total, server = dash.cell(last + 1, 3).value, dash.cell(last + 1, 5).value
        if total != server:
            problems.append(f"Dashboard total {total!r} != server {server!r}")
    return problems


class Client:
    def __init__(self) -> None:
        self.http = TestClient(create_app())
        self.ip = "10.9.8.7"
        r = self.http.post(
            "/api/v1/demo/sessions", headers=self.headers({"X-Requested-With": "SafeSite"})
        )
        if r.status_code != 201:
            raise SystemExit(f"could not start a demo session: {r.status_code} {r.text}")

    def headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        h = {"X-Forwarded-For": self.ip}
        token = self.http.cookies.get(CSRF_COOKIE)
        if token:
            h[CSRF_HEADER] = token
        return {**h, **(extra or {})}

    def download(self, path: str) -> bytes:
        r = self.http.get("/api/v1" + path, headers=self.headers())
        if r.status_code != 200:
            raise SystemExit(f"GET {path}: {r.status_code} {r.text[:300]}")
        return r.content


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--portfolio", type=Path)
    args = parser.parse_args(argv)
    work: Path = args.work
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    client = Client()
    failures: list[str] = []
    results: list[dict[str, Any]] = []
    for name, query in VARIANTS.items():
        folder = work / name
        folder.mkdir()
        xlsx = folder / "SafeSite_Analysis.xlsx"
        docx = folder / "SafeSite_Findings.docx"
        pdf = folder / "SafeSite_Findings.pdf"
        xlsx.write_bytes(client.download(f"/exports/analysis-workbook?{query}"))
        docx.write_bytes(client.download(f"/exports/findings-report?{query}&format=docx"))
        pdf.write_bytes(client.download(f"/exports/findings-report?{query}&format=pdf"))
        recalculated = convert(xlsx, "xlsx:Calc MS Excel 2007 XML", folder / "recalculated")
        problems = check_workbook(recalculated)
        docx_pdf = convert(docx, "pdf", folder / "rendered")
        page_counts = {"docx": pages(docx_pdf), "pdf": pages(pdf)}
        for kind, n in page_counts.items():
            if n != 2:
                problems.append(f"{kind} report has {n} pages, expected 2")
        failures += [f"{name}: {p}" for p in problems]
        results.append(
            {"variant": name, "query": query, "pages": page_counts, "problems": len(problems)}
        )
        docx_n, pdf_n = page_counts["docx"], page_counts["pdf"]
        print(f"{name:20} pages docx={docx_n} pdf={pdf_n} problems={len(problems)}")

    if args.portfolio:
        out: Path = args.portfolio
        out.mkdir(parents=True, exist_ok=True)
        base = work / "research-default"
        for f in ("SafeSite_Analysis.xlsx", "SafeSite_Findings.docx", "SafeSite_Findings.pdf"):
            shutil.copy(base / f, out / f)
        run(
            [
                "pdftoppm",
                "-r",
                "100",
                "-png",
                str(base / "rendered" / "SafeSite_Findings.pdf"),
                str(out / "findings-docx-page"),
            ]
        )
        run(
            [
                "pdftoppm",
                "-r",
                "100",
                "-png",
                str(base / "SafeSite_Findings.pdf"),
                str(out / "findings-pdf-page"),
            ]
        )
        sheet_pdf = convert(
            base / "recalculated" / "SafeSite_Analysis.xlsx", "pdf", base / "sheets"
        )
        reader = PdfReader(str(sheet_pdf))
        page = next(
            (
                i + 1
                for i, p in enumerate(reader.pages)
                if (p.extract_text() or "").lstrip().startswith("Dashboard")
            ),
            None,
        )
        if page is None:
            failures.append("portfolio: no Dashboard page found in the workbook PDF")
        else:
            run(
                [
                    "pdftoppm",
                    "-r",
                    "110",
                    "-png",
                    "-singlefile",
                    "-f",
                    str(page),
                    "-l",
                    str(page),
                    str(sheet_pdf),
                    str(out / "workbook-dashboard"),
                ]
            )
        print(f"portfolio written to {out}")

    for f in failures:
        print("FAIL", f)
    print("office check:", "FAILED" if failures else "passed", f"({len(VARIANTS)} variants)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
