"""Text hygiene for generated Office files."""

from __future__ import annotations

import io
import re
import zipfile

# Characters that are not allowed in XML 1.0 (Office files are XML inside a zip).
_ILLEGAL_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")
_FORMULA_START = ("=", "+", "-", "@", "\t", "\r", "\n")
EXCEL_CELL_LIMIT = 32_767


def clean_text(value: object, limit: int = EXCEL_CELL_LIMIT) -> str:
    """Strip characters Office cannot store and cap the length."""
    text = _ILLEGAL_XML.sub("", str(value))
    return text if len(text) <= limit else text[: limit - 1] + "…"


def looks_like_formula(text: str) -> bool:
    return text.lstrip(" \u00a0\x0b\x0c").startswith(_FORMULA_START)


_LATIN1 = {
    "\u2013": "-",
    "\u2014": "-",
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2026": "...",
    "\u2192": "->",
    "\u00d7": "x",
    "\u2264": "<=",
    "\u2265": ">=",
    "\u2022": "-",
    "\u00a0": " ",
}


def latin1(text: str) -> str:
    """PDF core fonts cover Latin-1 only: map common typography, replace anything else."""
    text = clean_text(text)
    for k, v in _LATIN1.items():
        text = text.replace(k, v)
    return text.encode("latin-1", "replace").decode("latin-1")


_APP_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" '
    'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
    "<Application>SafeSite</Application><Company></Company></Properties>"
)


def neutral_app_props(data: bytes) -> bytes:
    """Replace a package's extended properties (application, company) with neutral ones.

    Library defaults would otherwise name the library as the application."""
    src = zipfile.ZipFile(io.BytesIO(data))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            body = src.read(item.filename)
            if item.filename == "docProps/app.xml":
                body = _APP_XML.encode()
            dst.writestr(item, body)
    return out.getvalue()


def lower_first(text: str) -> str:
    """Lower-case only the first letter, so names inside stay as written (e.g. WCB-Alberta)."""
    return text[:1].lower() + text[1:]
