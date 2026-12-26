"""One-command scaffolder for new university presentation decks under decks/<course>_<slug>/."""

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip()).strip("_")
    return s or "Presentation"


def scaffold_deck(course: str, topic: str, members: int, theme: str) -> Path:
    folder_name = f"{slugify(course)}_{slugify(topic)}"
    deck_dir = ROOT / "decks" / folder_name
    for sub in ("assets", "output"):
        (deck_dir / sub).mkdir(parents=True, exist_ok=True)

    rubric_md = deck_dir / "rubric.md"
    if not rubric_md.exists():
        rubric_md.write_text(
            f"# Lecturer Rubric — {course}: {topic}\n\n"
            f"- **Course:** {course}\n"
            f"- **Topic:** {topic}\n"
            f"- **Theme:** `{theme}` (`colophon` | `exploded` | `rubric_white`)\n"
            f"- **Team Members:** {members}\n"
            f"- **Background Requirement:** (e.g., Pure White `#FFFFFF` or Archival Cream `#F6F1E4`)\n"
            f"- **Allowed Fonts:** (e.g., Cambria / Arial)\n"
            f"- **Font Sizes:** Title `36 pt`, Body `24-26 pt`\n"
            f"- **Allowed Colours:** Black, Blue, Green\n"
            f"- **Target Slide Count & Duration:** (e.g., 12 slides, 10 minutes)\n",
            encoding="utf-8",
        )

    build_py = deck_dir / "build.py"
    if not build_py.exists():
        build_py.write_text(
            f'"""Presentation builder for {course}: {topic}."""\n\n'
            f"import sys\n"
            f"from pathlib import Path\n\n"
            f"ROOT = Path(__file__).resolve().parents[2]\n"
            f"sys.path.insert(0, str(ROOT))\n\n"
            f"from engine import (\n"
            f"    get_theme,\n"
            f"    create_deck,\n"
            f"    apply_morph_transition,\n"
            f"    add_header_chrome,\n"
            f"    add_textbox,\n"
            f"    add_speaker_notes,\n"
            f")\n\n"
            f'DECK_DIR = Path(__file__).resolve().parent\n'
            f'PPTX_OUT_DIR = ROOT / "pptx_output"\n'
            f'PPTX_OUT_DIR.mkdir(parents=True, exist_ok=True)\n'
            f'OUT_PPTX = PPTX_OUT_DIR / "{folder_name}.pptx"\n'
            f'THEME = get_theme("{theme}")\n\n\n'
            f"def build() -> None:\n"
            f"    prs = create_deck()\n"
            f"    blank = prs.slide_layouts[6]\n"
            f"    total_slides = 2\n\n"
            f"    # Slide 1: Cover\n"
            f"    s1 = prs.slides.add_slide(blank)\n"
            f"    apply_morph_transition(s1, is_opening_slide=True)\n"
            f'    add_header_chrome(s1, THEME, 1, total_slides, "{course}", "{topic}", member_label="Member 1", two_col_seam=False)\n'
            f'    add_textbox(s1, 0.55, 2.0, 12.0, 1.5, "Uttara University — Department of CSE", font_name=THEME.body_font, font_pt=THEME.body_pt, color=THEME.ink)\n'
            f'    add_speaker_notes(s1, "Welcome everyone. Today we present {topic}.")\n\n'
            f"    # Slide 2: Overview\n"
            f"    s2 = prs.slides.add_slide(blank)\n"
            f"    apply_morph_transition(s2)\n"
            f'    add_header_chrome(s2, THEME, 2, total_slides, "{course}", "Key Objectives", member_label="Member 1", two_col_seam=True)\n'
            f'    add_textbox(s2, 0.55, 1.8, 5.8, 4.5, "• Objective 1\\n• Objective 2\\n• Objective 3", font_name=THEME.body_font, font_pt=THEME.body_pt, color=THEME.ink)\n'
            f'    add_speaker_notes(s2, "Here are our three core objectives.")\n\n'
            f"    prs.save(str(OUT_PPTX))\n"
            f'    print(f"Saved: {{OUT_PPTX}}")\n\n\n'
            f'if __name__ == "__main__":\n'
            f"    build()\n",
            encoding="utf-8",
        )

    guide_md = deck_dir / "output" / f"{folder_name}_Speaking_Script.md"
    if not guide_md.exists():
        guide_md.write_text(
            f"# Speaking Script — {course}: {topic}\n\n"
            f"**Team Size:** {members} member(s)\n\n"
            f"## Slide 1 — {topic} (Member 1 | ~45s)\n"
            f"- `[CLICK → OPEN]` Good morning/afternoon everyone. Today we are presenting **{topic}**.\n",
            encoding="utf-8",
        )

    return deck_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Scaffold a new university presentation deck folder.")
    parser.add_argument("--course", required=True, help="Course code, e.g. CSE0611201")
    parser.add_argument("--topic", required=True, help="Presentation topic title")
    parser.add_argument("--members", type=int, default=1, help="Number of team members")
    parser.add_argument("--theme", default="colophon", choices=["colophon", "exploded", "rubric_white"])
    args = parser.parse_args()

    path = scaffold_deck(args.course, args.topic, args.members, args.theme)
    print(f"Scaffolded new presentation deck at: {path}")


if __name__ == "__main__":
    main()
