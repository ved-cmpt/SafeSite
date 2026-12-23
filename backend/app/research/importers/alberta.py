"""Reproducible import of Alberta construction fatality statistics.

Source licence: Open Government Licence - Alberta.

Usage (developer machine, not the web app):

    python -m app.research.importers.alberta --raw-dir ../.research-raw --download
    python -m app.research.importers.alberta --raw-dir ../.research-raw

The script downloads four publisher PDFs from fixed open.alberta.ca URLs (never from user
input), checks their SHA-256 against provenance.json, parses the tables from the PDF text,
checks every row against the published totals and writes the two snapshot.csv files.
If a file has changed upstream it stops: definitions must be re-read before the snapshot is
replaced (pass --accept-new-files after that review to record the new hashes).

Needs the dev dependencies (pypdf and cryptography: the 2011 report is permission-encrypted).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
BY_TYPE = "ab-construction-fatalities-by-type"
BY_SUBSECTOR = "ab-construction-fatalities-by-subsector"
UNIT = "Fatality claims accepted by WCB-Alberta"
USER_AGENT = "SafeSite-research-import/1.0"

TYPE_CODES = {
    # original label -> stable category code
    "Motor Vehicle Incident": "motor_vehicle",
    "Motor vehicle incidents": "motor_vehicle",
    "Workplace Incident": "workplace_incident",
    "Workplace incidents": "workplace_incident",
    "Occupational Disease": "occupational_disease_illness",
    "Occupational illnesses": "occupational_disease_illness",
}
SUBSECTORS = [
    ("Construction Trade Services", "construction_trade_services"),
    ("Doors and Glass Installation and Repair", "doors_glass"),
    ("Industrial Construction", "industrial_construction"),
    ("Mechanical, Electrical and Insulation", "mechanical_electrical_insulation"),
    ("Roadbuilders", "roadbuilders"),
    ("Roofers", "roofers"),
    ("Scaffolders", "scaffolders"),
    ("Other Construction and Construction Trade Services", "other_construction"),
]


@dataclass(frozen=True)
class Cell:
    period: str
    code: str
    label: str
    row_type: str
    value: int


class ImportFailedError(RuntimeError):
    pass


def _text(path: Path, page: int) -> str:
    from pypdf import PdfReader  # dev dependency

    reader = PdfReader(str(path))
    return re.sub(r"\s+", " ", reader.pages[page - 1].extract_text() or "")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_2011_by_type(text: str) -> list[Cell]:
    """Table 5.1: types of occupational fatalities accepted by the WCB, 2006-2010."""
    if "Table 5.1" not in text:
        raise ImportFailedError("Table 5.1 not found on the expected page")
    labels = ["Motor Vehicle Incident", "Workplace Incident", "Occupational Disease"]
    cells: list[Cell] = []
    row = re.compile(r"\b(20(?:06|07|08|09|10)) (\d+) [\d.]+% (\d+) [\d.]+% (\d+) [\d.]+% (\d+)\b")
    found = row.findall(text)
    if [f[0] for f in found] != ["2006", "2007", "2008", "2009", "2010"]:
        raise ImportFailedError(f"Table 5.1 rows not as expected: {[f[0] for f in found]}")
    for year, *values in found:
        counts = [int(v) for v in values]
        if sum(counts[:3]) != counts[3]:
            raise ImportFailedError(f"Table 5.1 {year}: components do not add up to the total")
        pairs = zip(labels, counts[:3], strict=True)
        cells += [Cell(year, TYPE_CODES[lb], lb, "component", n) for lb, n in pairs]
        cells.append(Cell(year, "total", "Total", "total", counts[3]))
    totals = re.search(r"Total (\d+) [\d.]+% (\d+) [\d.]+% (\d+) [\d.]+% (\d+)", text)
    if not totals:
        raise ImportFailedError("Table 5.1 total row not found")
    for i, lb in enumerate(labels):
        column = sum(c.value for c in cells if c.label == lb)
        if column != int(totals.group(i + 1)):
            raise ImportFailedError(f"Table 5.1 column '{lb}' does not match its published total")
    return cells


def parse_2011_by_subsector(text: str) -> list[Cell]:
    """Table 5.2: fatalities accepted by the WCB by sub-sector, 2006-2010."""
    if "Table 5.2" not in text:
        raise ImportFailedError("Table 5.2 not found on the expected page")
    years = ["2006", "2007", "2008", "2009", "2010"]
    cells: list[Cell] = []
    for label, code in SUBSECTORS:
        m = re.search(re.escape(label) + r" (\d+) (\d+) (\d+) (\d+) (\d+) (\d+) [\d.]+%", text)
        if not m:
            raise ImportFailedError(f"Table 5.2 row '{label}' not found")
        counts = [int(v) for v in m.groups()]
        if sum(counts[:5]) != counts[5]:
            raise ImportFailedError(f"Table 5.2 row '{label}' does not add up to its total")
        pairs = zip(years, counts[:5], strict=True)
        cells += [Cell(y, code, label, "component", n) for y, n in pairs]
    total = re.search(
        r"Construction and Construction Trade Services (\d+) (\d+) (\d+) (\d+) (\d+) (\d+) 100\.0%",
        text,
    )
    if not total:
        raise ImportFailedError("Table 5.2 total row not found")
    for i, y in enumerate(years):
        published = int(total.group(i + 1))
        if sum(c.value for c in cells if c.period == y) != published:
            raise ImportFailedError(f"Table 5.2 {y}: sub-sectors do not add up to the total")
        label = "Construction and Construction Trade Services"
        cells.append(Cell(y, "total", label, "total", published))
    return cells


def parse_infographic(text: str, year: str) -> list[Cell]:
    """Sector overview, page 2: fatal injuries by type (year of injury, illness or fatality)."""
    if f"{year} injury, illness and fatality claims" not in text:
        raise ImportFailedError(f"{year} infographic: period statement not found")
    cells = []
    for label in ("Occupational illnesses", "Workplace incidents", "Motor vehicle incidents"):
        m = re.search(r"\b(\d+) " + label, text)
        if not m:
            raise ImportFailedError(f"{year} infographic: '{label}' not found")
        cells.append(Cell(year, TYPE_CODES[label], label, "component", int(m.group(1))))
    total = sum(c.value for c in cells)
    if not re.search(rf"\b{total} {cells[0].value} Occupational illnesses", text):
        raise ImportFailedError(f"{year} infographic: total {total} not found next to the types")
    cells.append(Cell(year, "total", "Fatal injuries", "total", total))
    return cells


def _write(key: str, cells: list[Cell]) -> Path:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["period", "category_code", "category_label", "row_type", "value", "unit"])
    for c in cells:
        w.writerow([c.period, c.code, c.label, c.row_type, c.value, UNIT])
    path = DATA_DIR / key / "snapshot.csv"
    path.write_text(out.getvalue(), encoding="utf-8", newline="")
    return path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--download", action="store_true", help="fetch the PDFs from open.alberta.ca")
    ap.add_argument("--accept-new-files", action="store_true")
    args = ap.parse_args(argv)

    prov_path = DATA_DIR / BY_TYPE / "provenance.json"
    provenance = json.loads(prov_path.read_text(encoding="utf-8"))
    files = {f["id"]: f for f in provenance["source_files"]}
    args.raw_dir.mkdir(parents=True, exist_ok=True)
    changed = []
    for f in files.values():
        path = args.raw_dir / f["file_name"]
        if args.download:
            if not f["file_url"].startswith("https://open.alberta.ca/"):
                raise ImportFailedError(f"unexpected source URL {f['file_url']}")
            req = urllib.request.Request(f["file_url"], headers={"User-Agent": USER_AGENT})  # noqa: S310
            with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310
                path.write_bytes(resp.read())
        if not path.exists():
            raise ImportFailedError(f"missing {path}; run with --download")
        digest = _sha256(path)
        if digest != f["sha256"]:
            changed.append((f, digest))
    if changed and not args.accept_new_files:
        for f, digest in changed:
            print(f"CHANGED upstream: {f['file_name']} sha256 {digest}", file=sys.stderr)
        print("Re-read the definitions, then rerun with --accept-new-files.", file=sys.stderr)
        return 2

    def page(file_id: str) -> str:
        f = files[file_id]
        return _text(args.raw_dir / f["file_name"], int(f["page"]))

    by_type = parse_2011_by_type(page("ab-2011-construction"))
    for year in ("2022", "2023", "2024"):
        by_type += parse_infographic(page(f"ab-{year}-construction-overview"), year)
    report = files["ab-2011-construction"]
    subsector = parse_2011_by_subsector(
        _text(args.raw_dir / report["file_name"], int(report["page"]) + 1)
    )

    print(_write(BY_TYPE, by_type), len(by_type), "rows")
    print(_write(BY_SUBSECTOR, subsector), len(subsector), "rows")
    if changed:
        for f, digest in changed:
            f["sha256"] = digest
        prov_path.write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
