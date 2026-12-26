"""Reusable Animated Presentation Materials Kit for Uttara University decks.

Combines NVIDIA GT 1030 GLSL shader rendering (`engine/gpu_renderer.py`) with
zero-dither Pillow vector overlays matched to the #F6F1E4 Colophon canvas.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFont
from pptx.util import Inches

_IS_FROZEN = getattr(sys, "frozen", False)
ROOT_DIR = Path(sys._MEIPASS) if _IS_FROZEN else Path(__file__).resolve().parent.parent
KIT_DIR = ROOT_DIR / "assets" / "motion_kit"
CATALOG_MD = KIT_DIR / "CATALOG.md"

CREAM = (246, 241, 228)       # #F6F1E4
PARCHMENT = (237, 230, 212)   # #EDE6D4
INK = (27, 26, 23)            # #1B1A17
UMBER = (94, 90, 80)          # #5E5A50
TAUPE = (182, 169, 142)       # #B6A98E
BLUE = (39, 67, 216)          # #2743D8
BLUE_PALE = (220, 227, 251)   # #DCE3FB
GREEN = (20, 108, 56)         # #146C38
GREEN_PALE = (214, 238, 222)  # #D6EEDE
OLIVE = (130, 177, 28)        # #82B11C
CYAN = (0, 198, 255)          # #00C6FF

MOTION_CATALOG: dict[str, dict] = {
    "bar_cobalt_cyan": {
        "filename": "bar_cobalt_cyan.gif",
        "size": "1200x16",
        "category": "Neon Chrome",
        "courses": "All Courses",
        "desc": "Cobalt -> cyan -> emerald colour-swapping top progress bar (GPU).",
    },
    "bar_emerald_lime": {
        "filename": "bar_emerald_lime.gif",
        "size": "1200x16",
        "category": "Neon Chrome",
        "courses": "Biology / Physics / GED",
        "desc": "Emerald -> olive -> teal colour-swapping top progress bar (GPU).",
    },
    "bar_navy_indigo": {
        "filename": "bar_navy_indigo.gif",
        "size": "1200x16",
        "category": "Neon Chrome",
        "courses": "CSE / Cyber / Formal",
        "desc": "Deep navy -> cobalt -> sky colour-swapping top progress bar (GPU).",
    },
    "rail_vertical_cobalt": {
        "filename": "rail_vertical_cobalt.gif",
        "size": "14x560",
        "category": "Neon Chrome",
        "courses": "All Courses",
        "desc": "Vertical neon margin rail for bullet columns (GPU).",
    },
    "divider_shimmer": {
        "filename": "divider_shimmer_rule.gif",
        "size": "1200x10",
        "category": "Neon Chrome",
        "courses": "All Courses",
        "desc": "Subtle horizontal shimmer section divider rule (GPU).",
    },
    "badge_live_pulse": {
        "filename": "badge_live_pulse.gif",
        "size": "96x96",
        "category": "Universal UI",
        "courses": "Demos / Hackathons / Live Labs",
        "desc": "Clean cobalt/emerald pulsing status dot badge on #F6F1E4.",
    },
    "title_thank_you": {
        "filename": "title_thank_you_clean.gif",
        "size": "960x220",
        "category": "Universal UI",
        "courses": "All Courses",
        "desc": "Crisp cobalt 'Thank You' finale plate with sweeping gradient bar.",
    },
    "neural_network": {
        "filename": "anim_neural_network.gif",
        "size": "900x560",
        "category": "Domain Diagram",
        "courses": "AI / ML / Deep Learning",
        "desc": "4-layer neural network with GPU synaptic pulses & layer labels.",
    },
    "bci_eeg": {
        "filename": "anim_bci_eeg_waves.gif",
        "size": "900x560",
        "category": "Domain Diagram",
        "courses": "BCI / Signals / Neuroscience",
        "desc": "3-channel animated EEG traces (Alpha / Beta / Gamma) with sweep cursor (GPU).",
    },
    "cyber_radar": {
        "filename": "anim_cyber_shield_scan.gif",
        "size": "900x560",
        "category": "Domain Diagram",
        "courses": "Cybersecurity / Networks",
        "desc": "Editorial radar sweep with concentric rings, ping blips & telemetry (GPU).",
    },
    "system_pipeline": {
        "filename": "anim_system_pipeline.gif",
        "size": "900x560",
        "category": "Domain Diagram",
        "courses": "CSE / ML Ops / Software Eng.",
        "desc": "4-stage architecture pipeline (DATA -> MODEL -> VERIFY -> DEPLOY) with packet flow.",
    },
    "kpi_bars": {
        "filename": "anim_kpi_bar_growth.gif",
        "size": "900x560",
        "category": "Domain Diagram",
        "courses": "All Research / Benchmarks",
        "desc": "Smoothly rising 4-bar benchmark chart with live percentages.",
    },
    "sorting_dsa": {
        "filename": "anim_sorting_bars.gif",
        "size": "900x560",
        "category": "Domain Diagram",
        "courses": "CSE / DSA / Competitive Programming",
        "desc": "Step-by-step animated sorting comparisons, swaps, and sorted emerald bars.",
    },
    "econ_supply_demand": {
        "filename": "anim_supply_demand_curve.gif",
        "size": "900x560",
        "category": "Domain Diagram",
        "courses": "ECO0311101 (Economics)",
        "desc": "Animated demand curve shift (D1 -> D2) moving equilibrium from E1 to E2.",
    },
}


def _load_font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    fonts_dir = Path(r"C:\Windows\Fonts")
    options = {
        "arial_bold": ["arialbd.ttf"],
        "arial": ["arial.ttf"],
        "cambria_bold": ["cambriab.ttf", "georgiab.ttf"],
        "cambria_italic": ["cambriai.ttf", "georgiai.ttf"],
        "cambria": ["cambria.ttc", "georgia.ttf"],
    }
    for fname in options.get(kind, ["arial.ttf"]):
        fp = fonts_dir / fname
        if fp.exists():
            return ImageFont.truetype(str(fp), size)
    return ImageFont.load_default()


def _draw_plate_chrome(img: Image.Image, title_left: str, tag_right: str) -> Image.Image:
    draw = ImageDraw.Draw(img)
    w, h = img.size
    draw.rectangle([16, 14, w - 16, 18], fill=OLIVE)
    f_hdr = _load_font("arial_bold", 15)
    draw.text((18, 25), title_left, font=f_hdr, fill=UMBER)
    rw = int(round(draw.textlength(tag_right, font=f_hdr)))
    draw.text((w - 18 - rw, 25), tag_right, font=f_hdr, fill=BLUE)
    draw.rectangle([16, h - 18, w - 16, h - 16], fill=TAUPE)
    return img


def _build_badge_live_pulse(out_path: Path) -> None:
    W, H, SS = 96, 96, 2
    N = 28
    frames: list[Image.Image] = []
    cx, cy = W * SS // 2, H * SS // 2
    for i in range(N):
        u = i / N
        img = Image.new("RGB", (W * SS, H * SS), CREAM)
        d = ImageDraw.Draw(img)
        # Outer pulsing ring
        r_out = int((22 + 52 * u) * 1.0)
        # Smooth blend toward cream as ring expands
        fade = 1.0 - (u ** 1.3)
        ring_col = tuple(int(CREAM[c] * (1.0 - fade) + GREEN[c] * fade) for c in range(3))
        if fade > 0.06:
            d.ellipse([cx - r_out, cy - r_out, cx + r_out, cy + r_out], outline=ring_col, width=4 * SS)
        # Soft halo
        r_halo = int((20 + 4 * math.sin(2 * math.pi * u)) * 1.45)
        d.ellipse([cx - r_halo, cy - r_halo, cx + r_halo, cy + r_halo], fill=BLUE_PALE)
        # Solid inner hub
        r_core = 24
        d.ellipse([cx - r_core, cy - r_core, cx + r_core, cy + r_core], fill=BLUE, outline=INK, width=3)
        d.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=CREAM)
        frames.append(img.resize((W, H), Image.Resampling.LANCZOS))
    from . import gpu_renderer as gr
    gr.save_zero_dither_gif(frames, out_path, fps=16, snap_bg_rgb=CREAM)


def _build_title_thank_you(out_path: Path) -> None:
    W, H, SS = 960, 220, 2
    N = 32
    frames: list[Image.Image] = []
    f_big = _load_font("cambria_bold", 104 * SS)
    f_sub = _load_font("arial_bold", 16 * SS)
    title = "Thank You"
    sub = "QUESTIONS & ACADEMIC DISCUSSION"

    for i in range(N):
        t = i / N
        img = Image.new("RGB", (W * SS, H * SS), CREAM)
        d = ImageDraw.Draw(img)

        tw = d.textlength(title, font=f_big)
        tx = (W * SS - tw) / 2.0
        d.text((tx, 20 * SS), title, font=f_big, fill=BLUE)

        sw = d.textlength(sub, font=f_sub)
        sx = (W * SS - sw) / 2.0
        d.text((sx, 148 * SS), sub, font=f_sub, fill=UMBER)

        # Animated sweeping neon gradient underline
        bx0, bx1 = 220 * SS, 740 * SS
        by0, by1 = 182 * SS, 191 * SS
        steps = 64
        seg_w = (bx1 - bx0) / steps
        for k in range(steps):
            u = k / steps
            wave = 0.5 + 0.5 * math.sin((u * 2.0 - t * 2.0) * math.pi)
            c = tuple(int(BLUE[ch] * (1.0 - wave) + CYAN[ch] * wave) for ch in range(3))
            d.rectangle([bx0 + k * seg_w, by0, bx0 + (k + 1) * seg_w + 1, by1], fill=c)

        frames.append(img.resize((W, H), Image.Resampling.LANCZOS))
    from . import gpu_renderer as gr
    gr.save_zero_dither_gif(frames, out_path, fps=16, snap_bg_rgb=CREAM)


def _build_neural_network_gif(out_path: Path) -> dict:
    from . import gpu_renderer as gr
    frames, info = gr.render_shader_frames(
        gr.NEURAL_PULSE_FRAGMENT,
        width=900,
        height=560,
        frames=28,
        uniforms={
            "u_bg": gr._hex_to_vec3("#F6F1E4"),
            "u_primary": gr._hex_to_vec3("#2743D8"),
            "u_accent": gr._hex_to_vec3("#146C38"),
        },
    )
    f_lbl = _load_font("arial_bold", 14)
    layer_info = [
        (0.14, "INPUT (3)", BLUE),
        (0.38, "HIDDEN 1 (5)", BLUE),
        (0.62, "HIDDEN 2 (5)", BLUE),
        (0.86, "OUTPUT (3)", GREEN),
    ]
    for img in frames:
        _draw_plate_chrome(img, "DIAGRAM · 4-LAYER NEURAL NETWORK", "FORWARD PASS · AI / ML")
        d = ImageDraw.Draw(img)
        for frac, lbl, col in layer_info:
            lw = d.textlength(lbl, font=f_lbl)
            d.text((frac * 900 - lw / 2.0, 504), lbl, font=f_lbl, fill=col)
    gr.save_zero_dither_gif(frames, out_path, fps=16, snap_bg_rgb=CREAM, colors=96)
    return info


def _build_bci_eeg_gif(out_path: Path) -> dict:
    from . import gpu_renderer as gr
    frames, info = gr.render_shader_frames(
        gr.EEG_BCI_SIGNAL_FRAGMENT,
        width=900,
        height=560,
        frames=36,
        uniforms={
            "u_bg": gr._hex_to_vec3("#F6F1E4"),
            "u_primary": gr._hex_to_vec3("#2743D8"),
            "u_accent": gr._hex_to_vec3("#146C38"),
        },
    )
    f_ch = _load_font("arial_bold", 16)
    f_sub = _load_font("cambria", 14)
    channels = [
        (146, "ALPHA", "8–12 Hz · Relaxed", BLUE),
        (280, "BETA", "13–30 Hz · Focused", GREEN),
        (409, "GAMMA", "30–80 Hz · Binding", INK),
    ]
    for img in frames:
        _draw_plate_chrome(img, "DIAGRAM · 3-CHANNEL EEG RECORDING", "BCI SIGNAL PROCESSING")
        d = ImageDraw.Draw(img)
        for y, name, desc, col in channels:
            d.rectangle([28, y + 3, 35, y + 40], fill=col)
            d.text((46, y), name, font=f_ch, fill=col)
            d.text((46, y + 22), desc, font=f_sub, fill=UMBER)
    gr.save_zero_dither_gif(frames, out_path, fps=18, snap_bg_rgb=CREAM)
    return info


def _build_cyber_radar_gif(out_path: Path) -> dict:
    from . import gpu_renderer as gr
    frames, info = gr.render_shader_frames(
        gr.RADAR_SCAN_FRAGMENT,
        width=900,
        height=560,
        frames=36,
        uniforms={
            "u_bg": gr._hex_to_vec3("#F6F1E4"),
            "u_primary": gr._hex_to_vec3("#2743D8"),
            "u_accent": gr._hex_to_vec3("#146C38"),
        },
    )
    f_lbl = _load_font("arial_bold", 14)
    f_val = _load_font("cambria_bold", 19)
    f_sub = _load_font("cambria", 14)
    cards = [
        (124, "PACKET FILTER", "Active · Layer 3/4", "Inspecting inbound headers", BLUE),
        (252, "THREAT RADAR", "3 Ping Checks", "Anomaly sweep running live", GREEN),
        (380, "ZERO-TRUST MONITOR", "Least Privilege", "Session tokens verified", INK),
    ]
    for i, img in enumerate(frames):
        _draw_plate_chrome(img, "DIAGRAM · NETWORK DEFENCE RADAR", "CYBERSECURITY")
        d = ImageDraw.Draw(img)
        active = (i // 12) % 3
        for idx, (y, hdr, val, sub, col) in enumerate(cards):
            bg = BLUE_PALE if (idx == active and col == BLUE) else (GREEN_PALE if idx == active else PARCHMENT)
            border = col if idx == active else TAUPE
            d.rectangle([545, y, 868, y + 104], fill=bg, outline=border, width=2)
            d.rectangle([545, y, 553, y + 104], fill=col)
            d.text((568, y + 14), hdr, font=f_lbl, fill=col)
            d.text((568, y + 38), val, font=f_val, fill=INK)
            d.text((568, y + 69), sub, font=f_sub, fill=UMBER)
    gr.save_zero_dither_gif(frames, out_path, fps=18, snap_bg_rgb=CREAM)
    return info


def build_pipeline_gif(
    output_path: Path,
    stages: list[tuple[str, str, str]] | None = None,
    title_left: str = "DIAGRAM · 4-STAGE ARCHITECTURE PIPELINE",
    tag_right: str = "CSE / ML SYSTEM",
) -> Path:
    """Create a reusable animated 4-stage pipeline diagram GIF."""
    if stages is None:
        stages = [
            ("01", "DATA", "Ingest & Clean"),
            ("02", "MODEL", "Train on GPU"),
            ("03", "VERIFY", "Test & Audit"),
            ("04", "DEPLOY", "Serve Live"),
        ]
    W, H = 900, 560
    N = 36
    frames: list[Image.Image] = []
    f_num = _load_font("arial_bold", 20)
    f_title = _load_font("cambria_bold", 24)
    f_sub = _load_font("cambria", 16)
    f_note = _load_font("arial_bold", 14)

    box_w, box_h = 166, 178
    gap = 42
    start_x = (W - (4 * box_w + 3 * gap)) // 2
    y_top = 185

    for i in range(N):
        t = i / N
        active = int(t * 4) % 4
        img = Image.new("RGB", (W, H), CREAM)
        _draw_plate_chrome(img, title_left, tag_right)
        d = ImageDraw.Draw(img)

        # Horizontal backbone track behind stages
        d.line([(start_x + 40, y_top + box_h // 2), (start_x + 4 * box_w + 3 * gap - 40, y_top + box_h // 2)], fill=TAUPE, width=3)

        # Travelling data packets across gaps
        for g in range(3):
            x0 = start_x + (g + 1) * box_w + g * gap
            x1 = x0 + gap
            ym = y_top + box_h // 2
            d.line([(x0 + 2, ym), (x1 - 2, ym)], fill=BLUE, width=2)
            pu = (t * 4.0) % 1.0
            px = x0 + pu * (x1 - x0)
            p_col = GREEN if g == 2 else BLUE
            d.ellipse([px - 6, ym - 6, px + 6, ym + 6], fill=p_col, outline=INK, width=1)

        # Stage boxes
        for s_idx, (num, label, desc) in enumerate(stages[:4]):
            bx = start_x + s_idx * (box_w + gap)
            is_act = s_idx == active
            col = GREEN if s_idx == 3 else BLUE
            bg = (GREEN_PALE if s_idx == 3 else BLUE_PALE) if is_act else PARCHMENT
            outline = col if is_act else TAUPE
            d.rectangle([bx, y_top, bx + box_w, y_top + box_h], fill=bg, outline=outline, width=3 if is_act else 2)
            d.rectangle([bx, y_top, bx + box_w, y_top + 6], fill=col)

            nw = d.textlength(num, font=f_num)
            d.text((bx + (box_w - nw) / 2, y_top + 28), num, font=f_num, fill=col)
            lw = d.textlength(label, font=f_title)
            d.text((bx + (box_w - lw) / 2, y_top + 70), label, font=f_title, fill=INK)
            dw = d.textlength(desc, font=f_sub)
            d.text((bx + (box_w - dw) / 2, y_top + 114), desc, font=f_sub, fill=UMBER)

        status_txt = f"ACTIVE STAGE: {stages[active][0]} · {stages[active][1]}  ({stages[active][2]})"
        sw = d.textlength(status_txt, font=f_note)
        sx = (W - sw) / 2
        d.rectangle([sx - 20, 424, sx + sw + 20, 464], fill=PARCHMENT, outline=TAUPE, width=2)
        d.text((sx, 436), status_txt, font=f_note, fill=BLUE if active < 3 else GREEN)

        frames.append(img)

    from . import gpu_renderer as gr
    gr.save_zero_dither_gif(frames, output_path, fps=16, snap_bg_rgb=CREAM)
    return output_path


def build_kpi_chart_gif(
    output_path: Path,
    labels: list[str] | None = None,
    values: list[float] | None = None,
    unit: str = "%",
    title_left: str = "CHART · MODEL ACCURACY BENCHMARK",
    tag_right: str = "RESULTS",
) -> Path:
    """Create a reusable animated comparative bar chart GIF."""
    if labels is None:
        labels = ["Baseline", "SVM", "Random\nForest", "CNN\nModel"]
    if values is None:
        values = [68.0, 79.0, 86.0, 94.0]
    W, H = 900, 560
    N = 34
    frames: list[Image.Image] = []
    f_val = _load_font("cambria_bold", 24)
    f_lbl = _load_font("arial_bold", 15)
    f_axis = _load_font("arial", 13)

    gx0, gx1 = 110, 845
    gy_base, gy_top = 445, 110
    chart_h = gy_base - gy_top
    max_val = max(100.0, max(values) * 1.1)

    for i in range(N):
        # Smooth grow over first 20 frames, hold on final 14 frames
        raw_u = min(1.0, i / 20.0)
        ease = 1.0 - (1.0 - raw_u) ** 3

        img = Image.new("RGB", (W, H), CREAM)
        _draw_plate_chrome(img, title_left, tag_right)
        d = ImageDraw.Draw(img)

        # Horizontal grid lines
        for pct in (0, 25, 50, 75, 100):
            yy = gy_base - int((pct / max_val) * chart_h)
            d.line([(gx0, yy), (gx1, yy)], fill=TAUPE if pct == 0 else (222, 214, 198), width=2 if pct == 0 else 1)
            tl = f"{pct}{unit}"
            tw = d.textlength(tl, font=f_axis)
            d.text((gx0 - tw - 14, yy - 8), tl, font=f_axis, fill=UMBER)

        n_bars = len(labels)
        slot_w = (gx1 - gx0) / n_bars
        bar_w = int(slot_w * 0.56)

        for b_idx, (lbl, target) in enumerate(zip(labels, values)):
            val = target * ease
            bh = int((val / max_val) * chart_h)
            bx = int(gx0 + b_idx * slot_w + (slot_w - bar_w) / 2)
            col = GREEN if b_idx == n_bars - 1 else (BLUE if b_idx >= 1 else (115, 120, 128))
            d.rectangle([bx, gy_base - bh, bx + bar_w, gy_base], fill=col, outline=INK, width=2)

            v_txt = f"{val:.0f}{unit}"
            vw = d.textlength(v_txt, font=f_val)
            d.text((bx + (bar_w - vw) / 2, gy_base - bh - 34), v_txt, font=f_val, fill=col)

            for li, line in enumerate(lbl.split("\n")):
                lw = d.textlength(line, font=f_lbl)
                d.text((bx + (bar_w - lw) / 2, gy_base + 14 + li * 20), line, font=f_lbl, fill=INK)

        frames.append(img)

    from . import gpu_renderer as gr
    gr.save_zero_dither_gif(frames, output_path, fps=16, snap_bg_rgb=CREAM)
    return output_path


def _build_sorting_bars_gif(out_path: Path) -> None:
    arr = [64, 28, 86, 42, 74, 18, 54, 92]
    # Pre-record bubble sort steps
    states: list[tuple[list[int], tuple[int, int] | None, int]] = [(arr[:], None, 0)]
    work = arr[:]
    n = len(work)
    for end in range(n - 1, 0, -1):
        swapped = False
        for j in range(end):
            states.append((work[:], (j, j + 1), n - 1 - end))
            if work[j] > work[j + 1]:
                work[j], work[j + 1] = work[j + 1], work[j]
                states.append((work[:], (j, j + 1), n - 1 - end))
                swapped = True
        if not swapped:
            break
    for _ in range(6):
        states.append((work[:], None, n))

    W, H = 900, 560
    frames: list[Image.Image] = []
    f_lbl = _load_font("arial_bold", 16)
    f_note = _load_font("cambria", 16)
    gx0, gx1 = 105, 795
    gy_base = 445
    max_h = 310
    slot = (gx1 - gx0) / n
    bw = int(slot * 0.68)

    for vals, pair, sorted_cnt in states:
        img = Image.new("RGB", (W, H), CREAM)
        _draw_plate_chrome(img, "DIAGRAM · SORTING ALGORITHM TRACE", "CSE · DSA · O(n²)")
        d = ImageDraw.Draw(img)
        d.line([(gx0 - 15, gy_base), (gx1 + 15, gy_base)], fill=TAUPE, width=2)

        for idx, v in enumerate(vals):
            bx = int(gx0 + idx * slot + (slot - bw) / 2)
            bh = int((v / 100.0) * max_h)
            is_sorted = idx >= n - sorted_cnt
            is_active = pair is not None and idx in pair
            col = GREEN if is_sorted else (BLUE if is_active else PARCHMENT)
            text_col = CREAM if (is_sorted or is_active) else INK
            d.rectangle([bx, gy_base - bh, bx + bw, gy_base], fill=col, outline=INK, width=2)
            vt = str(v)
            vw = d.textlength(vt, font=f_lbl)
            d.text((bx + (bw - vw) / 2, gy_base - 28), vt, font=f_lbl, fill=text_col)

        if sorted_cnt >= n:
            msg = "SORTED: All elements placed in ascending order."
            mc = GREEN
        elif pair is not None:
            msg = f"Comparing index {pair[0]} and index {pair[1]}  (swap if left > right)"
            mc = BLUE
        else:
            msg = "Initial unsorted array"
            mc = UMBER
        mw = d.textlength(msg, font=f_note)
        d.text(((W - mw) / 2, 476), msg, font=f_note, fill=mc)
        frames.append(img)

    from . import gpu_renderer as gr
    gr.save_zero_dither_gif(frames, out_path, fps=10, snap_bg_rgb=CREAM)


def _build_supply_demand_gif(out_path: Path) -> None:
    W, H = 900, 560
    N = 36
    frames: list[Image.Image] = []
    f_lbl = _load_font("arial_bold", 15)
    f_big = _load_font("cambria_bold", 18)
    f_sub = _load_font("cambria", 15)

    gx0, gx1 = 120, 790
    gy0, gy1 = 442, 98  # gy0=bottom (Q axis), gy1=top (P axis)

    def px(q: float) -> float:
        return gx0 + (q / 100.0) * (gx1 - gx0)

    def py(p: float) -> float:
        return gy0 - (p / 100.0) * (gy0 - gy1)

    for i in range(N):
        # Smooth shift out (0->1) then hold
        raw = min(1.0, i / 20.0)
        shift = 24.0 * (1.0 - (1.0 - raw) ** 3)  # D shifts from intercept 90 -> 114

        img = Image.new("RGB", (W, H), CREAM)
        _draw_plate_chrome(img, "DIAGRAM · DEMAND SHIFT & EQUILIBRIUM", "ECONOMICS · ECO0311101")
        d = ImageDraw.Draw(img)

        # Subtle grid
        for tick in (20, 40, 60, 80):
            d.line([(px(tick), gy1), (px(tick), gy0)], fill=(228, 222, 208), width=1)
            d.line([(gx0, py(tick)), (gx1, py(tick))], fill=(228, 222, 208), width=1)

        # Axes
        d.line([(gx0, gy0), (gx1 + 18, gy0)], fill=INK, width=3)
        d.line([(gx0, gy0), (gx0, gy1 - 14)], fill=INK, width=3)
        d.text((gx1 - 66, gy0 + 12), "Quantity (Q)", font=f_lbl, fill=INK)
        d.text((gx0 - 90, gy1 - 4), "Price (P)", font=f_lbl, fill=INK)

        # Supply curve: P = 10 + 0.8 * Q
        d.line([(px(5), py(14)), (px(95), py(86))], fill=INK, width=4)
        d.text((px(80), py(95)), "Supply (S)", font=f_lbl, fill=INK)

        # Original Demand D1: P = 90 - 0.8 * Q (use Cambria Bold so Unicode subscripts render crisply)
        d.line([(px(5), py(86)), (px(95), py(14))], fill=TAUPE, width=3)
        d.text((px(81), py(12)), "D\u2081", font=f_big, fill=UMBER)

        # Shifted Demand D2: P = (90 + shift) - 0.8 * Q
        q_start = max(5.0, (shift + 90.0 - 95.0) / 0.8)
        q_end = min(98.0, (shift + 90.0 - 8.0) / 0.8)
        d.line(
            [(px(q_start), py(90.0 + shift - 0.8 * q_start)), (px(q_end), py(90.0 + shift - 0.8 * q_end))],
            fill=BLUE,
            width=4,
        )
        d.text((px(q_end) + 6, py(90.0 + shift - 0.8 * q_end) - 18), "D\u2082", font=f_big, fill=BLUE)

        # Initial Equilibrium E1: 10+0.8Q = 90-0.8Q -> Q=50, P=50
        q1, p1 = 50.0, 50.0
        for yy in range(int(py(p1)), gy0, 10):
            d.line([(px(q1), yy), (px(q1), min(yy + 5, gy0))], fill=TAUPE, width=2)
        for xx in range(gx0, int(px(q1)), 10):
            d.line([(xx, py(p1)), (min(xx + 5, px(q1)), py(p1))], fill=TAUPE, width=2)
        d.ellipse([px(q1) - 7, py(p1) - 7, px(q1) + 7, py(p1) + 7], fill=UMBER, outline=INK, width=2)
        d.text((px(q1) - 36, py(p1) - 28), "E\u2081", font=f_big, fill=UMBER)

        # Live Equilibrium E2: 10+0.8Q = 90+shift-0.8Q -> Q=50+shift/1.6
        q2 = 50.0 + shift / 1.6
        p2 = 10.0 + 0.8 * q2
        for yy in range(int(py(p2)), gy0, 10):
            d.line([(px(q2), yy), (px(q2), min(yy + 5, gy0))], fill=GREEN, width=2)
        for xx in range(gx0, int(px(q2)), 10):
            d.line([(xx, py(p2)), (min(xx + 5, px(q2)), py(p2))], fill=GREEN, width=2)
        d.ellipse([px(q2) - 9, py(p2) - 9, px(q2) + 9, py(p2) + 9], fill=GREEN, outline=INK, width=2)
        if shift > 4.0:
            d.text((px(q2) + 12, py(p2) - 32), "E\u2082", font=f_big, fill=GREEN)

        # Live readout badge at bottom right (clear of Quantity (Q) label)
        d.rectangle([585, 492, 868, 530], fill=GREEN_PALE, outline=GREEN, width=2)
        d.text((612, 502), f"Q = {q2:.1f}   \u00b7   P = {p2:.1f}", font=f_lbl, fill=GREEN)
        d.text((120, 502), "Demand rises (D\u2081 \u2192 D\u2082): higher price & quantity at E\u2082", font=f_sub, fill=INK)

        frames.append(img)

    from . import gpu_renderer as gr
    gr.save_zero_dither_gif(frames, out_path, fps=16, snap_bg_rgb=CREAM)


def write_catalog_md() -> Path:
    lines = [
        "# Animated Presentation Materials Catalog",
        "",
        "Reusable, lightweight, background-matched (`#F6F1E4`) GIFs generated with the **NVIDIA GT 1030 (`moderngl`)** and zero-dither Pillow rendering.",
        "",
        "## Quick Python Usage",
        "",
        "```python",
        "from engine.motion_kit import add_motion_plate, build_kpi_chart_gif, build_pipeline_gif",
        "",
        "# Insert any catalog asset onto a python-pptx slide:",
        'add_motion_plate(slide, "neural_network", x=6.80, y=1.65, w=5.95, h=3.70, morph_name="!!plate_nn")',
        'add_motion_plate(slide, "bar_cobalt_cyan", x=0.55, y=0.26, w=6.10, h=0.06, morph_name="!!progress_fill")',
        "```",
        "",
        "## Assets",
        "",
        "| Key | File | Size | Resolution | Category | Best Courses | Description |",
        "|---|---|---|---|---|---|---|",
    ]
    for key, meta in MOTION_CATALOG.items():
        fp = KIT_DIR / meta["filename"]
        kb = f"{fp.stat().st_size // 1024} KB" if fp.exists() else "pending"
        lines.append(
            f"| `{key}` | `{meta['filename']}` | {kb} | {meta['size']} | {meta['category']} | {meta['courses']} | {meta['desc']} |"
        )
    lines.append("")
    CATALOG_MD.write_text("\n".join(lines), encoding="utf-8")
    return CATALOG_MD


def ensure_motion_kit(force: bool = False) -> tuple[dict[str, Path], dict[str, dict]]:
    """Generate any missing (or all, if force=True) motion kit GIFs and update CATALOG.md."""
    if not force:
        existing = {k: KIT_DIR / v["filename"] for k, v in MOTION_CATALOG.items()}
        if all(p.exists() for p in existing.values()):
            return existing, {}

    from . import gpu_renderer as gr

    KIT_DIR.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}
    timings: dict[str, dict] = {}

    def _p(key: str) -> Path:
        return KIT_DIR / MOTION_CATALOG[key]["filename"]

    # 1. Neon Chrome (GPU)
    gpu_bars = [
        ("bar_cobalt_cyan",  "#2743D8", "#00C6FF", "#146C38"),
        ("bar_emerald_lime", "#146C38", "#82B11C", "#0D9488"),
        ("bar_navy_indigo",  "#0F172A", "#2743D8", "#38BDF8"),
    ]
    for key, c1, c2, c3 in gpu_bars:
        out = _p(key)
        paths[key] = out
        if force or not out.exists():
            _, info = gr.render_progress_bar_gif(out, c1, c2, c3, width=1200, height=16, frames=36, fps=20)
            timings[key] = info

    out = _p("rail_vertical_cobalt")
    paths["rail_vertical_cobalt"] = out
    if force or not out.exists():
        _, info = gr.render_shader_gif(
            out,
            fragment_shader=gr.VERTICAL_RAIL_FRAGMENT,
            width=14,
            height=560,
            frames=36,
            fps=20,
            uniforms={
                "u_c1": gr._hex_to_vec3("#2743D8"),
                "u_c2": gr._hex_to_vec3("#00C6FF"),
                "u_c3": gr._hex_to_vec3("#146C38"),
            },
        )
        timings["rail_vertical_cobalt"] = info

    out = _p("divider_shimmer")
    paths["divider_shimmer"] = out
    if force or not out.exists():
        _, info = gr.render_shader_gif(
            out,
            fragment_shader=gr.SHIMMER_DIVIDER_FRAGMENT,
            width=1200,
            height=10,
            frames=36,
            fps=20,
            uniforms={
                "u_bg": gr._hex_to_vec3("#F6F1E4"),
                "u_c1": gr._hex_to_vec3("#2743D8"),
                "u_c2": gr._hex_to_vec3("#146C38"),
            },
        )
        timings["divider_shimmer"] = info

    # 2. Universal UI
    out = _p("badge_live_pulse")
    paths["badge_live_pulse"] = out
    if force or not out.exists():
        _build_badge_live_pulse(out)

    out = _p("title_thank_you")
    paths["title_thank_you"] = out
    if force or not out.exists():
        _build_title_thank_you(out)

    # 3. GPU-backed Domain Diagrams
    for key, builder in [
        ("neural_network", _build_neural_network_gif),
        ("bci_eeg", _build_bci_eeg_gif),
        ("cyber_radar", _build_cyber_radar_gif),
    ]:
        out = _p(key)
        paths[key] = out
        if force or not out.exists():
            timings[key] = builder(out)

    # 4. Crisp Vector/Chart Domain Diagrams
    out = _p("system_pipeline")
    paths["system_pipeline"] = out
    if force or not out.exists():
        build_pipeline_gif(out)

    out = _p("kpi_bars")
    paths["kpi_bars"] = out
    if force or not out.exists():
        build_kpi_chart_gif(out)

    out = _p("sorting_dsa")
    paths["sorting_dsa"] = out
    if force or not out.exists():
        _build_sorting_bars_gif(out)

    out = _p("econ_supply_demand")
    paths["econ_supply_demand"] = out
    if force or not out.exists():
        _build_supply_demand_gif(out)

    write_catalog_md()
    return paths, timings


def add_motion_plate(
    slide,
    key: str,
    x: float,
    y: float,
    w: float,
    h: float,
    morph_name: Optional[str] = None,
):
    """Add a motion kit GIF to a slide by catalog key (auto-generates if missing)."""
    if key not in MOTION_CATALOG:
        raise KeyError(f"Unknown motion kit key {key!r}. Available: {sorted(MOTION_CATALOG)}")
    fp = KIT_DIR / MOTION_CATALOG[key]["filename"]
    if not fp.exists():
        ensure_motion_kit(force=False)
    pic = slide.shapes.add_picture(str(fp), Inches(x), Inches(y), width=Inches(w), height=Inches(h))
    if morph_name:
        pic.name = morph_name
    return pic


if __name__ == "__main__":
    paths, timings = ensure_motion_kit(force=True)
    print(f"Generated {len(paths)} motion assets in {KIT_DIR}")
    for k, t_info in timings.items():
        print(f"  GPU {k:22s}: {t_info['elapsed_ms']:6.1f} ms  ({t_info['renderer']})")
    print(f"Updated catalog: {CATALOG_MD}")
