"""Build the interactive 8-slide Motion_Materials_Showcase.pptx demonstrating every asset in
engine/motion_kit.py on SRG's #F6F1E4 Colophon archival canvas.
"""

import sys
from dataclasses import replace
from pathlib import Path

from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from engine import motion_kit as mk  # noqa: E402
from engine.pptx_core import (  # noqa: E402
    add_box,
    add_header_chrome,
    add_line,
    add_textbox,
    apply_morph_transition,
    create_deck,
    set_slide_bg,
)
from engine.theme import THEMES  # noqa: E402

OUT_PPTX = ROOT_DIR / "pptx_output" / "Motion_Materials_Showcase.pptx"
TOTAL = 8


def _add_footer_chrome(slide, theme, slide_num: int, total_slides: int, label: str) -> None:
    add_box(slide, 0.55, 7.04, 0.38, 0.025, fill_rgb=theme.accent_rule, morph_name="!!left_tick")
    add_box(slide, 12.40, 7.04, 0.38, 0.025, fill_rgb=theme.accent_rule, morph_name="!!right_tick")
    add_textbox(slide, 0.55, 7.10, 8.50, 0.28, label, "Arial", 9, theme.muted, bold=True)
    add_textbox(slide, 10.50, 7.10, 2.28, 0.28, f"{slide_num:02d} / {total_slides:02d}", "Arial", 9, theme.muted, bold=True, align=PP_ALIGN.RIGHT)


def _add_plate_caption(slide, theme, x: float, y: float, w: float, label: str, desc: str) -> None:
    box = add_box(slide, x, y, w, 0.70, fill_rgb=theme.panel, border_rgb=theme.hairline, border_pt=0.75)
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = Inches(0.14)
    tf.margin_right = Inches(0.12)
    p = tf.paragraphs[0]
    r0 = p.add_run()
    r0.text = f"{label}: "
    r0.font.name = "Arial"
    r0.font.size = Pt(12)
    r0.font.bold = True
    r0.font.color.rgb = theme.blue
    r1 = p.add_run()
    r1.text = desc
    r1.font.name = "Cambria"
    r1.font.size = Pt(13)
    r1.font.color.rgb = theme.ink


def _add_bullets(slide, theme, x: float, y: float, w: float, items: list[tuple[str, str]]) -> None:
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(4.5))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.05)
    tf.margin_right = Inches(0.05)
    for i, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(18)
        p.line_spacing = 1.15
        rb = p.add_run()
        rb.text = "\u25aa  "
        rb.font.name = "Arial"
        rb.font.size = Pt(18)
        rb.font.bold = True
        rb.font.color.rgb = theme.blue
        rl = p.add_run()
        rl.text = f"{lead}: "
        rl.font.name = "Cambria"
        rl.font.size = Pt(21)
        rl.font.bold = True
        rl.font.color.rgb = theme.ink
        rt = p.add_run()
        rt.text = body
        rt.font.name = "Cambria"
        rt.font.size = Pt(21)
        rt.font.color.rgb = theme.green


def build_showcase() -> Path:
    mk.ensure_motion_kit(force=False)
    theme = replace(THEMES["colophon"], mono_font="Arial")
    prs = create_deck()
    blank = prs.slide_layouts[6]

    # ------------------------------------------------------------------
    # SLIDE 1: Cover
    # ------------------------------------------------------------------
    s1 = prs.slides.add_slide(blank)
    set_slide_bg(s1, theme.canvas)
    add_box(s1, 0.55, 0.26, 12.23, 0.06, fill_rgb=theme.panel, morph_name="!!progress_track")
    mk.add_motion_plate(s1, "bar_cobalt_cyan", 0.55, 0.26, 12.23, 0.06, morph_name="!!progress_fill")
    p_node = s1.shapes.add_picture(
        str(ROOT_DIR / "assets" / "anim_4k_progress_node.gif"),
        Inches(12.66), Inches(0.17), width=Inches(0.24), height=Inches(0.24),
    )
    p_node.name = "!!progress_node"

    uu_logo = ROOT_DIR / "assets" / "uu_logo_clean.png"
    if uu_logo.exists():
        s1.shapes.add_picture(str(uu_logo), Inches(0.65), Inches(0.58), width=Inches(1.85))

    mk.add_motion_plate(s1, "badge_live_pulse", 11.45, 0.62, 0.62, 0.62)
    add_textbox(s1, 9.75, 0.78, 1.65, 0.30, "14 GPU / VECTOR GIFS", "Arial", 11, theme.green, bold=True, align=PP_ALIGN.RIGHT)

    add_box(s1, 0.65, 2.15, 0.70, 0.05, fill_rgb=theme.blue, morph_name="!!left_margin_rail")
    add_textbox(s1, 0.65, 2.38, 11.8, 1.65, "Animated Presentation\nMaterials Kit", "Cambria", 54, theme.ink, bold=True)
    mk.add_motion_plate(s1, "divider_shimmer", 0.65, 4.42, 8.80, 0.09)
    add_textbox(
        s1, 0.65, 4.72, 9.5, 0.85,
        "Reusable GT 1030 GPU shaders & zero-dither diagrams for CSE, AI/ML, BCI, Cybersecurity & Economics.",
        "Cambria", 20, theme.green,
    )
    add_line(s1, 0.55, 6.95, 12.78, 6.95, theme.hairline, 0.75, morph_name="!!header_rule")
    _add_footer_chrome(s1, theme, 1, TOTAL, "UTTARA UNIVERSITY  ·  MOTION MATERIALS PACK")
    apply_morph_transition(s1, is_opening_slide=True)

    # ------------------------------------------------------------------
    # SLIDE 2: Neon Chrome & Progress Rails
    # ------------------------------------------------------------------
    s2 = prs.slides.add_slide(blank)
    add_header_chrome(s2, theme, 2, TOTAL, "CHROME & RAILS", "Neon Progress Bars & Margin Accents", two_col_seam=False)
    add_box(s2, 0.28, 1.48, 0.05, 5.15, fill_rgb=theme.blue, morph_name="!!left_margin_rail")

    chrome_rows = [
        ("bar_cobalt_cyan",  "Cobalt -> Cyan -> Emerald",   "Default universal deck bar (GPU)", 1.90),
        ("bar_emerald_lime", "Emerald -> Olive -> Teal",    "Physics, Bio & GED decks (GPU)",   3.05),
        ("bar_navy_indigo",  "Navy -> Cobalt -> Sky",       "CSE, Cyber & Formal decks (GPU)",  4.20),
        ("divider_shimmer",  "Horizontal Shimmer Divider",  "Subtle section break rule (GPU)",  5.35),
    ]
    for key, title, sub, yy in chrome_rows:
        add_textbox(s2, 0.65, yy - 0.34, 6.0, 0.30, title, "Cambria", 16, theme.ink, bold=True)
        add_textbox(s2, 6.50, yy - 0.32, 3.8, 0.28, sub, "Arial", 11, theme.muted)
        mk.add_motion_plate(s2, key, 0.65, yy, 9.60, 0.14 if "bar_" in key else 0.10)

    # Vertical rail & live badge showcase on right
    add_textbox(s2, 10.75, 1.56, 2.0, 0.30, "VERTICAL RAIL", "Arial", 11, theme.blue, bold=True, align=PP_ALIGN.CENTER)
    mk.add_motion_plate(s2, "rail_vertical_cobalt", 11.68, 1.95, 0.14, 3.15)
    add_textbox(s2, 10.75, 5.30, 2.0, 0.30, "LIVE PULSE", "Arial", 11, theme.green, bold=True, align=PP_ALIGN.CENTER)
    mk.add_motion_plate(s2, "badge_live_pulse", 11.40, 5.65, 0.70, 0.70)

    _add_footer_chrome(s2, theme, 2, TOTAL, "ENGINE/MOTION_KIT.PY  ·  GPU CHROME")
    apply_morph_transition(s2)

    # ------------------------------------------------------------------
    # SLIDE 3: AI & Machine Learning
    # ------------------------------------------------------------------
    s3 = prs.slides.add_slide(blank)
    add_header_chrome(s3, theme, 3, TOTAL, "AI & ML", "Neural Networks & System Pipelines", two_col_seam=False)
    add_box(s3, 0.28, 1.48, 0.05, 5.15, fill_rgb=theme.blue, morph_name="!!left_margin_rail")

    mk.add_motion_plate(s3, "neural_network", 0.55, 1.72, 5.95, 3.70)
    _add_plate_caption(s3, theme, 0.55, 5.62, 5.95, "KEY: neural_network", "GT 1030 synaptic pulse shader (900x560).")

    mk.add_motion_plate(s3, "system_pipeline", 6.83, 1.72, 5.95, 3.70)
    _add_plate_caption(s3, theme, 6.83, 5.62, 5.95, "KEY: system_pipeline", "4-stage data-to-deploy flow diagram.")

    _add_footer_chrome(s3, theme, 3, TOTAL, "REUSABLE FOR ML & RESEARCH TALKS")
    apply_morph_transition(s3)

    # ------------------------------------------------------------------
    # SLIDE 4: Brain-Computer Interface (BCI)
    # ------------------------------------------------------------------
    s4 = prs.slides.add_slide(blank)
    add_header_chrome(s4, theme, 4, TOTAL, "BCI & SIGNALS", "Live Multi-Channel EEG Visuals", two_col_seam=True)
    add_box(s4, 0.28, 1.48, 0.05, 5.15, fill_rgb=theme.green, morph_name="!!left_margin_rail")

    _add_bullets(s4, theme, 0.55, 1.92, 5.75, [
        ("Alpha (8–12 Hz)", "Calm resting rhythm rendered smoothly on GPU."),
        ("Beta (13–30 Hz)", "Focused motor-imagery task band."),
        ("Gamma (30–80 Hz)", "High-frequency cortical binding bursts."),
        ("Key", "Use add_motion_plate(slide, 'bci_eeg', ...)."),
    ])
    mk.add_motion_plate(s4, "bci_eeg", 6.84, 1.70, 5.94, 3.70)
    _add_plate_caption(s4, theme, 6.84, 5.62, 5.94, "KEY: bci_eeg", "Zero-dither 3-channel shader + sweep cursor.")

    _add_footer_chrome(s4, theme, 4, TOTAL, "BCI RESEARCH & SIGNAL PROCESSING")
    apply_morph_transition(s4)

    # ------------------------------------------------------------------
    # SLIDE 5: Cybersecurity
    # ------------------------------------------------------------------
    s5 = prs.slides.add_slide(blank)
    add_header_chrome(s5, theme, 5, TOTAL, "CYBERSECURITY", "Network Defence & Threat Radar", two_col_seam=True)
    add_box(s5, 0.28, 1.48, 0.05, 5.15, fill_rgb=theme.blue, morph_name="!!left_margin_rail")

    _add_bullets(s5, theme, 0.55, 1.92, 5.75, [
        ("Packet Filter", "Layer 3/4 header inspection highlight."),
        ("Threat Radar", "Live concentric sweep with ping blips."),
        ("Zero-Trust", "Cycling status telemetry for Kali labs."),
        ("Key", "Use add_motion_plate(slide, 'cyber_radar', ...)."),
    ])
    mk.add_motion_plate(s5, "cyber_radar", 6.84, 1.70, 5.94, 3.70)
    _add_plate_caption(s5, theme, 6.84, 5.62, 5.94, "KEY: cyber_radar", "Editorial radar shader + active card highlight.")

    _add_footer_chrome(s5, theme, 5, TOTAL, "CYBERSECURITY LAB & DEFENCE PRESENTATIONS")
    apply_morph_transition(s5)

    # ------------------------------------------------------------------
    # SLIDE 6: CSE / DSA & Benchmarks
    # ------------------------------------------------------------------
    s6 = prs.slides.add_slide(blank)
    add_header_chrome(s6, theme, 6, TOTAL, "CSE & DATA", "Algorithm Traces & Benchmark Charts", two_col_seam=False)
    add_box(s6, 0.28, 1.48, 0.05, 5.15, fill_rgb=theme.green, morph_name="!!left_margin_rail")

    mk.add_motion_plate(s6, "sorting_dsa", 0.55, 1.72, 5.95, 3.70)
    _add_plate_caption(s6, theme, 0.55, 5.62, 5.95, "KEY: sorting_dsa", "Animated comparison & swap trace.")

    mk.add_motion_plate(s6, "kpi_bars", 6.83, 1.72, 5.95, 3.70)
    _add_plate_caption(s6, theme, 6.83, 5.62, 5.95, "KEY: kpi_bars", "Customizable via build_kpi_chart_gif().")

    _add_footer_chrome(s6, theme, 6, TOTAL, "DSA, COMPETITIVE PROGRAMMING & RESULTS")
    apply_morph_transition(s6)

    # ------------------------------------------------------------------
    # SLIDE 7: Economics (ECO0311101)
    # ------------------------------------------------------------------
    s7 = prs.slides.add_slide(blank)
    add_header_chrome(s7, theme, 7, TOTAL, "ECO0311101", "Supply & Demand Equilibrium Shift", two_col_seam=True)
    add_box(s7, 0.28, 1.48, 0.05, 5.15, fill_rgb=theme.blue, morph_name="!!left_margin_rail")

    _add_bullets(s7, theme, 0.55, 1.92, 5.75, [
        ("Initial State", "Supply S meets D₁ at equilibrium E₁."),
        ("Demand Shift", "D₁ shifts smoothly right to D₂."),
        ("Live Readout", "Equilibrium rises to higher Q and P at E₂."),
        ("Key", "Use key 'econ_supply_demand'."),
    ])
    mk.add_motion_plate(s7, "econ_supply_demand", 6.84, 1.70, 5.94, 3.70)
    _add_plate_caption(s7, theme, 6.84, 5.62, 5.94, "KEY: econ_supply_demand", "Built ready for ECO0311101 presentations.")

    _add_footer_chrome(s7, theme, 7, TOTAL, "FALL 2026 ECONOMICS READY")
    apply_morph_transition(s7)

    # ------------------------------------------------------------------
    # SLIDE 8: Finale & Quick Usage
    # ------------------------------------------------------------------
    s8 = prs.slides.add_slide(blank)
    set_slide_bg(s8, theme.canvas)
    add_box(s8, 0.55, 0.26, 12.23, 0.06, fill_rgb=theme.panel, morph_name="!!progress_track")
    mk.add_motion_plate(s8, "bar_cobalt_cyan", 0.55, 0.26, 12.23, 0.06, morph_name="!!progress_fill")
    p_node8 = s8.shapes.add_picture(
        str(ROOT_DIR / "assets" / "anim_4k_progress_node.gif"),
        Inches(12.66), Inches(0.17), width=Inches(0.24), height=Inches(0.24),
    )
    p_node8.name = "!!progress_node"
    add_box(s8, 0.28, 1.48, 0.05, 5.15, fill_rgb=theme.green, morph_name="!!left_margin_rail")
    add_line(s8, 0.55, 1.40, 12.78, 1.40, theme.hairline, 0.75, morph_name="!!header_rule")

    mk.add_motion_plate(s8, "title_thank_you", 1.86, 1.95, 9.60, 2.20)
    code_card = add_box(s8, 2.15, 4.55, 9.03, 1.65, fill_rgb=theme.panel, border_rgb=theme.blue, border_pt=1.25)
    tf = code_card.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = Inches(0.32)
    tf.margin_right = Inches(0.32)
    p0 = tf.paragraphs[0]
    p0.space_after = Pt(6)
    r0 = p0.add_run()
    r0.text = "QUICK REUSE IN ANY FUTURE DECK"
    r0.font.name = "Arial"
    r0.font.size = Pt(11)
    r0.font.bold = True
    r0.font.color.rgb = theme.blue

    p1 = tf.add_paragraph()
    r1 = p1.add_run()
    r1.text = "from engine.motion_kit import add_motion_plate\nadd_motion_plate(slide, \"neural_network\", 6.84, 1.70, 5.94, 3.70)"
    r1.font.name = "Arial"
    r1.font.size = Pt(15)
    r1.font.color.rgb = theme.ink

    _add_footer_chrome(s8, theme, 8, TOTAL, "CATALOG: ASSETS/MOTION_KIT/CATALOG.MD")
    apply_morph_transition(s8)

    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPTX))
    print(f"Saved showcase deck: {OUT_PPTX}")
    return OUT_PPTX


if __name__ == "__main__":
    build_showcase()
