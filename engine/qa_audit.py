"""Automated PPTX QA Auditor: checks 16:9 canvas, Morph XML, !! pairs, fonts, word count, media & notes."""

import argparse
import sys
from collections import defaultdict
from pathlib import Path

from pptx import Presentation

NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
NS_MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
NS_P159 = "http://schemas.microsoft.com/office/powerpoint/2015/09/main"


def _has_morph_xml(slide) -> tuple[bool, bool]:
    """Return (has_morph, valid_xml_order_before_timing)."""
    sld = slide._element
    has_morph = sld.find(f".//{{{NS_P159}}}morph") is not None

    children = list(sld)
    timing_idx = next((i for i, el in enumerate(children) if el.tag == f"{{{NS_P}}}timing"), None)
    trans_idx = next(
        (
            i
            for i, el in enumerate(children)
            if el.tag in (f"{{{NS_P}}}transition", f"{{{NS_MC}}}AlternateContent")
        ),
        None,
    )
    order_ok = True
    if timing_idx is not None and trans_idx is not None and trans_idx > timing_idx:
        order_ok = False
    return has_morph, order_ok


def audit_pptx(
    pptx_path: Path,
    allowed_fonts: list[str] | None = None,
    min_body_pt: float | None = None,
    max_words: int = 90,
) -> int:
    if not pptx_path.exists():
        print(f"[FAIL] File not found: {pptx_path}")
        return 1

    prs = Presentation(str(pptx_path))
    w_in = prs.slide_width.inches
    h_in = prs.slide_height.inches
    ratio = w_in / h_in if h_in else 0.0

    fails: list[str] = []
    warns: list[str] = []
    morph_names_by_slide: dict[str, list[int]] = defaultdict(list)

    print(f"=== PPTX QA AUDIT: {pptx_path.name} ===")
    print(f"Slides: {len(prs.slides)} | Canvas: {w_in:.3f} x {h_in:.3f} in (aspect {ratio:.3f})")

    if abs(ratio - (16 / 9)) > 0.03:
        fails.append(f"Canvas aspect ratio is {ratio:.3f} (expected 16:9 = 1.778).")

    allowed_lower = {f.strip().lower() for f in allowed_fonts} if allowed_fonts else None

    for idx, slide in enumerate(prs.slides, start=1):
        has_morph, order_ok = _has_morph_xml(slide)
        if not order_ok:
            fails.append(f"Slide {idx:02d}: transition element appears AFTER <p:timing> (invalid ECMA-376 order).")
        if idx > 1 and not has_morph:
            warns.append(f"Slide {idx:02d}: no p159:morph transition detected.")

        word_count = 0
        pic_count = 0
        fonts_used: set[str] = set()
        small_runs: list[float] = []

        for shape in slide.shapes:
            if shape.name and shape.name.startswith("!!"):
                morph_names_by_slide[shape.name].append(idx)
            if shape.shape_type == 13:  # PICTURE
                pic_count += 1
            if shape.has_text_frame:
                for p in shape.text_frame.paragraphs:
                    word_count += len(p.text.split())
                    for r in p.runs:
                        if not r.text.strip():
                            continue
                        if r.font.name:
                            fonts_used.add(r.font.name)
                            if allowed_lower and r.font.name.lower() not in allowed_lower:
                                fails.append(f"Slide {idx:02d}: disallowed font '{r.font.name}'.")
                        if r.font.size is not None and min_body_pt is not None:
                            pt_val = r.font.size.pt
                            if pt_val < min_body_pt:
                                small_runs.append(pt_val)

        notes_len = 0
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes_len = len(slide.notes_slide.notes_text_frame.text.split())

        if word_count > max_words:
            warns.append(f"Slide {idx:02d}: {word_count} words exceeds crowding threshold ({max_words}).")
        if small_runs:
            warns.append(
                f"Slide {idx:02d}: {len(small_runs)} text run(s) below {min_body_pt} pt (min {min(small_runs):.1f} pt)."
            )

        morph_tag = "MORPH" if has_morph else ("OPEN" if idx == 1 else "NONE ")
        print(
            f"  Slide {idx:02d} | {morph_tag} | words={word_count:3d} | imgs={pic_count:2d} "
            f"| notes={notes_len:3d}w | fonts={', '.join(sorted(fonts_used)) or 'default'}"
        )

    # Check !! morph continuity
    paired = [k for k, v in morph_names_by_slide.items() if len(v) >= 2]
    orphans = [k for k, v in morph_names_by_slide.items() if len(v) == 1]
    print(f"Morph '!!' objects: {len(paired)} paired across slides, {len(orphans)} single-slide.")
    if orphans:
        warns.append(f"Single-slide '!!' shapes (verify intentionality): {', '.join(sorted(orphans)[:8])}")

    print("\n--- Summary ---")
    for w in warns:
        print(f"[WARN] {w}")
    for f in fails:
        print(f"[FAIL] {f}")

    if not fails and not warns:
        print("[PASS] Zero failures and zero warnings.")
    elif not fails:
        print(f"[PASS WITH WARNINGS] 0 failures, {len(warns)} warning(s).")
    else:
        print(f"[FAILED] {len(fails)} failure(s), {len(warns)} warning(s).")

    return 1 if fails else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit a .pptx presentation for Morph XML and rubric compliance.")
    parser.add_argument("pptx", type=Path, help="Path to the .pptx file")
    parser.add_argument("--allowed-fonts", type=str, default="", help="Comma-separated allowed font names")
    parser.add_argument("--min-body-pt", type=float, default=None, help="Warn if any text run is below this pt size")
    parser.add_argument("--max-words", type=int, default=90, help="Warn if a slide exceeds this word count")
    args = parser.parse_args()

    allowed = [f.strip() for f in args.allowed_fonts.split(",") if f.strip()] or None
    return audit_pptx(args.pptx, allowed_fonts=allowed, min_body_pt=args.min_body_pt, max_words=args.max_words)


if __name__ == "__main__":
    sys.exit(main())
