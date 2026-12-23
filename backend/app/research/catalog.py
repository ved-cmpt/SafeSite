"""Read-only research datasets bundled with the app (loaded once, kept in memory)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from app.core.errors import not_found
from app.research.contract import Dataset, load

DATA_DIR = Path(__file__).resolve().parent / "data"
DEFAULT_KEY = "ab-construction-fatalities-by-type"


@lru_cache(maxsize=1)
def datasets() -> dict[str, Dataset]:
    out: dict[str, Dataset] = {}
    for directory in sorted(DATA_DIR.iterdir()):
        if (directory / "snapshot.csv").is_file():
            ds = load(directory)
            out[ds.key] = ds
    # Default first, then the rest by title.
    return dict(sorted(out.items(), key=lambda kv: (kv[0] != DEFAULT_KEY, kv[1].meta["title"])))


def get(key: str | None) -> Dataset:
    ds = datasets().get(key or DEFAULT_KEY)
    if ds is None:
        raise not_found("Dataset")
    return ds
