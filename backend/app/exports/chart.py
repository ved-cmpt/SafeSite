"""A labelled horizontal bar chart as PNG, for the Word and PDF reports (Pillow only)."""

from __future__ import annotations

import io

from PIL import Image, ImageDraw, ImageFont

from app.exports.model import Analysis

BAR = (37, 125, 224)
INK = (30, 42, 59)
MUTED = (86, 98, 117)
GRID = (226, 230, 236)
SCALE = 2  # draw at 2x for crisp print


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    return ImageFont.load_default(size=size * SCALE)


def _fit(draw: ImageDraw.ImageDraw, text: str, font: object, width: int) -> str:
    if draw.textlength(text, font=font) <= width:  # type: ignore[arg-type]
        return text
    while text and draw.textlength(text + "…", font=font) > width:  # type: ignore[arg-type]
        text = text[:-1]
    return text + "…"


def _nice_step(peak: int) -> int:
    """A round tick step giving at most six ticks (1, 2, 5, 10, 20, 25, 50, ...)."""
    for step in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 5000, 10000):
        if peak / step <= 5:
            return step
    return int(10 ** len(str(peak)))


def category_chart(a: Analysis) -> bytes | None:
    """None when nothing was recorded: the report then explains the gap instead of a blank chart."""
    cats = list(a.categories)
    if not cats or not any(c.count for c in cats):
        return None
    w, row_h, top, label_w, right = 1100, 46, 70, 330, 170
    h = top + row_h * len(cats) + 60
    img = Image.new("RGB", (w * SCALE, h * SCALE), "white")
    d = ImageDraw.Draw(img)
    f_title, f_label, f_small = _font(19), _font(15), _font(13)
    title = f"{a.unit} by {a.dimension.lower()}"
    d.text(
        (10 * SCALE, 12 * SCALE), _fit(d, title, f_title, (w - 20) * SCALE), font=f_title, fill=INK
    )
    sub = f"{', '.join(v for k, v in a.filters if k in ('Periods', 'From', 'To', 'Site'))} · n = {a.observations}"
    d.text(
        (10 * SCALE, 40 * SCALE), _fit(d, sub, f_small, (w - 20) * SCALE), font=f_small, fill=MUTED
    )
    step = _nice_step(max(c.count or 0 for c in cats))
    ticks = 1 + -(-max(c.count or 0 for c in cats) // step)
    peak = step * (ticks - 1) or 1
    plot_w = w - label_w - right
    for i in range(ticks):
        x = (label_w + plot_w * i / max(ticks - 1, 1)) * SCALE
        d.line(
            [(x, (top - 6) * SCALE), (x, (top + row_h * len(cats)) * SCALE)], fill=GRID, width=SCALE
        )
        d.text(
            (x - 6 * SCALE, (top + row_h * len(cats) + 8) * SCALE),
            str(step * i),
            font=f_small,
            fill=MUTED,
        )
    for i, c in enumerate(cats):
        y = top + i * row_h
        d.text(
            (10 * SCALE, (y + 12) * SCALE),
            _fit(d, c.label, f_label, (label_w - 24) * SCALE),
            font=f_label,
            fill=INK,
        )
        length = plot_w * (c.count or 0) / peak
        d.rectangle(
            [
                (label_w * SCALE, (y + 9) * SCALE),
                ((label_w + max(length, 1)) * SCALE, (y + row_h - 9) * SCALE),
            ],
            fill=BAR,
        )
        value = "unknown" if c.count is None else f"{c.count} ({c.share}%)"
        d.text(((label_w + length + 8) * SCALE, (y + 12) * SCALE), value, font=f_label, fill=INK)
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
