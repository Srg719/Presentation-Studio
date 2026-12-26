"""Offline Phosphor Bold SVG Icon Studio for Presentation Studio.

Indexes the bundled icon set from ``assets/icons/bold/`` (1,500+ crisp vector
icons, <1 MB total) and renders palette-matched 900x560 visual plates via
PyMuPDF + Pillow with near-zero CPU/memory overhead.
"""

from __future__ import annotations

import hashlib
import io
import re
import sys
from pathlib import Path
from typing import Any, Optional

import pymupdf as fitz
from PIL import Image, ImageDraw, ImageFont

TARGET_W = 900
TARGET_H = 560

IS_FROZEN = getattr(sys, "frozen", False)
ROOT_DIR = Path(__file__).resolve().parent.parent
BUNDLE_DIR = Path(sys._MEIPASS) if IS_FROZEN else ROOT_DIR
ICONS_DIR = BUNDLE_DIR / "assets" / "icons" / "bold"

_ICON_NAME_RE = re.compile(r"^[a-z0-9-]+$")
_HEX6_RE = re.compile(r"^[0-9A-Fa-f]{6}$")

_CURATED_DEFAULTS: tuple[str, ...] = (
    "brain", "cpu", "chart-bar", "shield-check", "atom", "flask",
    "book-open", "presentation-chart", "code", "database", "globe", "lightbulb",
    "rocket-launch", "target", "trend-up", "users-three", "dna", "lightning",
    "lock-key", "magnifying-glass", "scales", "compass", "stack", "sparkle",
)

_SYNONYMS: dict[str, tuple[str, ...]] = {
    "eeg": ("brain", "wave-sine", "heartbeat"),
    "neuro": ("brain", "wave-sine", "heartbeat"),
    "bci": ("brain", "cpu", "wave-sine"),
    "cyber": ("shield-check", "lock-key", "fingerprint", "warning"),
    "security": ("shield-check", "lock-key", "shield-warning"),
    "hack": ("shield-warning", "warning", "lock-key"),
    "network": ("globe", "lock-key", "compass"),
    "ml": ("cpu", "brain", "sparkle", "chart-bar"),
    "ai": ("sparkle", "brain", "cpu"),
    "data": ("chart-bar", "trend-up", "compass"),
    "econ": ("chart-bar", "trend-up", "coins", "bank"),
    "market": ("chart-bar", "trend-up", "coins"),
    "finance": ("bank", "coins", "chart-bar", "briefcase"),
    "code": ("lightbulb", "compass", "stack"),
    "algo": ("compass", "stack", "trend-up"),
    "dsa": ("stack", "compass", "chart-bar"),
    "bio": ("dna", "leaf", "heartbeat", "microscope"),
    "med": ("heartbeat", "first-aid-kit", "stethoscope", "dna"),
    "health": ("heartbeat", "hospital", "pill", "shield-plus"),
    "medical": ("heartbeat", "first-aid-kit", "stethoscope", "hospital"),
    "disease": ("warning", "first-aid-kit", "shield-warning", "heartbeat"),
    "cancer": ("shield-warning", "heartbeat", "microscope", "first-aid"),
    "smoke": ("fire", "wind", "warning", "prohibit"),
    "smoking": ("prohibit", "wind", "warning", "fire"),
    "nicotine": ("prohibit", "brain", "heartbeat", "warning"),
    "tobacco": ("prohibit", "leaf", "warning", "fire"),
    "lung": ("wind", "heartbeat", "shield-plus", "first-aid"),
    "lungs": ("wind", "heartbeat", "shield-plus", "first-aid"),
    "respiratory": ("wind", "heartbeat", "shield-plus", "stethoscope"),
    "withdrawal": ("clock-countdown", "hourglass", "brain", "heartbeat"),
    "addiction": ("brain", "warning", "prohibit", "shield-plus"),
    "dopamine": ("brain", "wave-sine", "sparkle", "heartbeat"),
    "receptor": ("brain", "atom", "dna", "wave-sine"),
    "craving": ("hourglass", "clock-countdown", "warning", "brain"),
    "recovery": ("shield-plus", "check-circle", "trend-up", "heart"),
    "prevention": ("shield-check", "prohibit", "check-circle", "shield-plus"),
    "policy": ("scales", "gavel", "scroll", "shield-check"),
    "law": ("scales", "gavel", "scroll", "book-open"),
    "ethics": ("scales", "check-circle", "shield-check", "users-three"),
    "energy": ("lightning", "sun", "battery-charging", "wind"),
    "solar": ("sun", "lightning", "battery-charging"),
    "climate": ("leaf", "globe", "thermometer", "plant"),
    "environment": ("leaf", "plant", "tree", "globe"),
    "physics": ("atom", "wave-sine", "compass"),
    "chem": ("flask", "test-tube", "atom"),
    "chemistry": ("flask", "test-tube", "atom"),
    "biology": ("dna", "microscope", "leaf", "heartbeat"),
    "psychology": ("brain", "heart", "users-three", "lightbulb"),
    "history": ("scroll", "book-open", "hourglass", "globe"),
    "education": ("graduation-cap", "book-open", "chalkboard-teacher", "lightbulb"),
    "team": ("users-three", "briefcase", "check-circle"),
    "math": ("chart-bar", "trend-up", "compass"),
}

_INDEX_CACHE: Optional[list[dict[str, Any]]] = None


def _build_index() -> list[dict[str, Any]]:
    global _INDEX_CACHE
    if _INDEX_CACHE is not None:
        return _INDEX_CACHE
    entries: list[dict[str, Any]] = []
    if ICONS_DIR.exists():
        for fp in sorted(ICONS_DIR.glob("*-bold.svg")):
            name = fp.name[:-9]  # strip '-bold.svg'
            label = name.replace("-", " ").title()
            entries.append({
                "name": name,
                "label": label,
                "filename": fp.name,
                "tokens": set(name.split("-")),
                "url": f"/assets/icons/bold/{fp.name}",
            })
    _INDEX_CACHE = entries
    return entries


def count_icons() -> int:
    return len(_build_index())


def search_icons(query: str = "", limit: int = 24) -> list[dict[str, str]]:
    """Return instant offline ranked matches from the bundled Phosphor Bold SVG pack."""
    items = _build_index()
    if not items:
        return []
    limit = max(1, min(60, int(limit)))
    clean_q = re.sub(r"\s+", " ", str(query or "")).strip().lower()

    if not clean_q:
        by_name = {it["name"]: it for it in items}
        picked: list[dict[str, str]] = []
        for nm in _CURATED_DEFAULTS:
            if nm in by_name:
                it = by_name[nm]
                picked.append({
                    "name": it["name"],
                    "label": it["label"],
                    "filename": it["filename"],
                    "url": it["url"],
                })
        if len(picked) < limit:
            seen = {p["name"] for p in picked}
            for it in items:
                if it["name"] in seen:
                    continue
                picked.append({
                    "name": it["name"],
                    "label": it["label"],
                    "filename": it["filename"],
                    "url": it["url"],
                })
                if len(picked) >= limit:
                    break
        return picked[:limit]

    q_words = [w for w in re.findall(r"[a-z0-9]+", clean_q) if w]
    expanded: list[str] = list(q_words)
    for w in q_words:
        if w in _SYNONYMS:
            expanded.extend(_SYNONYMS[w])

    scored: list[tuple[int, str, dict[str, Any]]] = []
    for it in items:
        name = it["name"]
        tokens = it["tokens"]
        score = 0
        if name == clean_q.replace(" ", "-"):
            score += 200
        elif name.startswith(clean_q.replace(" ", "-")):
            score += 90
        elif clean_q.replace(" ", "-") in name:
            score += 50
        for idx, w in enumerate(expanded):
            weight = 3 if idx < len(q_words) else 1
            if w in tokens:
                score += 18 * weight
            elif w in name:
                score += 8 * weight
        if score > 0:
            scored.append((-score, name, it))

    scored.sort(key=lambda x: (x[0], x[1]))
    return [
        {
            "name": it["name"],
            "label": it["label"],
            "filename": it["filename"],
            "url": it["url"],
        }
        for _, _, it in scored[:limit]
    ]


def _clean_hex(val: str, fallback: str) -> str:
    s = str(val or "").strip().lstrip("#")
    return s.upper() if _HEX6_RE.match(s) else fallback.upper()


def _hex_tuple(h: str) -> tuple[int, int, int]:
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _blend(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return (
        int(round(a[0] * (1.0 - t) + b[0] * t)),
        int(round(a[1] * (1.0 - t) + b[1] * t)),
        int(round(a[2] * (1.0 - t) + b[2] * t)),
    )


def _load_label_font(size: int) -> ImageFont.FreeTypeFont:
    fonts_dir = Path(r"C:\Windows\Fonts")
    for fname in ("segoeuib.ttf", "calibrib.ttf", "arialbd.ttf", "arial.ttf"):
        fp = fonts_dir / fname
        if fp.exists():
            return ImageFont.truetype(str(fp), size)
    return ImageFont.load_default()


def render_icon_plate(
    icon_name: str,
    canvas_hex: str = "#F6F1E4",
    panel_hex: str = "#EDE6D4",
    primary_hex: str = "#2743D8",
    secondary_hex: str = "#146C38",
    label: str = "",
    save_dir: Path | None = None,
) -> dict[str, str]:
    """Render a crisp 900x560 palette-matched JPEG plate containing a Phosphor Bold SVG icon."""
    clean_name = str(icon_name or "").strip().lower()
    if clean_name.endswith("-bold.svg"):
        clean_name = clean_name[:-9]
    if not clean_name or not _ICON_NAME_RE.match(clean_name):
        raise ValueError("Invalid icon name")
    if save_dir is None:
        raise ValueError("save_dir is required")

    svg_path = (ICONS_DIR / f"{clean_name}-bold.svg").resolve()
    try:
        svg_path.relative_to(ICONS_DIR.resolve())
    except ValueError as exc:
        raise ValueError("Invalid icon name") from exc
    if not svg_path.exists() or not svg_path.is_file():
        raise ValueError(f"Icon '{clean_name}' not found")

    c_hex = _clean_hex(canvas_hex, "F6F1E4")
    p_hex = _clean_hex(panel_hex, "EDE6D4")
    pr_hex = _clean_hex(primary_hex, "2743D8")
    sc_hex = _clean_hex(secondary_hex, "146C38")
    caption = (str(label or "").strip() or clean_name.replace("-", " ").title())[:80]

    digest = hashlib.sha256(f"{clean_name}|{c_hex}|{p_hex}|{pr_hex}|{sc_hex}|{caption}".encode("utf-8")).hexdigest()[:12]
    fname = f"ic_{digest}.jpg"
    save_dir = Path(save_dir)
    save_dir.mkdir(parents=True, exist_ok=True)
    dest = save_dir / fname

    canvas_rgb = _hex_tuple(c_hex)
    panel_rgb = _hex_tuple(p_hex)
    pri_rgb = _hex_tuple(pr_hex)
    sec_rgb = _hex_tuple(sc_hex)

    svg_text = svg_path.read_text(encoding="utf-8")
    colored_svg = svg_text.replace("currentColor", f"#{pr_hex}")
    if f"#{pr_hex}" not in colored_svg:
        colored_svg = colored_svg.replace("<svg ", f'<svg fill="#{pr_hex}" ', 1)

    with fitz.open(stream=colored_svg.encode("utf-8"), filetype="svg") as doc:
        pix = doc[0].get_pixmap(dpi=220, alpha=True)
        icon_im = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGBA")
        icon_im.thumbnail((236, 236), resample=Image.Resampling.LANCZOS)

    im = Image.new("RGB", (TARGET_W, TARGET_H), canvas_rgb)
    draw = ImageDraw.Draw(im)

    ring_border = _blend(panel_rgb, pri_rgb, 0.28)
    ring_fill = _blend(panel_rgb, pri_rgb, 0.09)
    sec_rule = _blend(panel_rgb, sec_rgb, 0.65)

    # Outer clean panel plate
    draw.rounded_rectangle([24, 24, TARGET_W - 24, TARGET_H - 24], radius=24, fill=panel_rgb, outline=ring_border, width=2)
    # Subtle top accent bar
    draw.rounded_rectangle([24, 24, TARGET_W - 24, 34], radius=6, fill=pri_rgb)

    # Center medallion behind SVG icon
    cx, cy = TARGET_W // 2, 242
    rad = 152
    draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=ring_fill, outline=ring_border, width=3)

    # Paste anti-aliased RGBA icon
    px = cx - icon_im.width // 2
    py = cy - icon_im.height // 2
    im.paste(icon_im, (px, py), icon_im)

    # Crisp label & accent rule underneath
    draw.rounded_rectangle([cx - 56, 422, cx + 56, 428], radius=3, fill=sec_rule)
    font = _load_label_font(28)
    text_w = draw.textlength(caption, font=font)
    max_text_w = TARGET_W - 120
    if text_w > max_text_w:
        font = _load_label_font(22)
        text_w = draw.textlength(caption, font=font)
    draw.text(((TARGET_W - text_w) / 2, 444), caption, font=font, fill=pri_rgb)

    im.save(str(dest), format="JPEG", quality=92, optimize=True)
    return {
        "filename": fname,
        "path": str(dest),
        "url": f"/uploads-slide-images/{fname}",
        "source": "icon",
        "caption": caption,
    }
