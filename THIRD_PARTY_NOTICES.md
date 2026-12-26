# Third-Party Notices

Presentation Studio incorporates selected lightweight open-source assets and algorithmic ideas from the following projects:

## Presenton
- **Source:** https://github.com/presenton/presenton
- **License:** Apache License 2.0
- **Adopted ideas / resources:**
  - Bundled Phosphor Bold icon SVG set (see `assets/icons/bold/`).
  - Score-based heading and section chunking strategy adapted in `engine/document_studio.py` using local `pymupdf` and `python-docx`.
  - Direct content voice rules (`DIRECT_CONTENT_VOICE_RULES`) adapted for AI slide drafting prompts in `engine/deck_studio.py`.
  - Log-ratio aspect matching helper (`_closest_ratio_option`) adapted in `engine/image_studio.py`.

## Phosphor Icons
- **Source:** https://phosphoricons.com
- **License:** MIT License
- **Location:** `assets/icons/bold/*.svg` and `assets/icons/placeholder.svg`

> Permission is hereby granted, free of charge, to any person obtaining a copy
> of this software and associated documentation files (the "Software"), to deal
> in the Software without restriction, including without limitation the rights
> to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
> copies of the Software, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all
> copies or substantial portions of the Software.

## beautiful-html-templates
- **Source:** https://github.com/zarazhangrui/beautiful-html-templates
- **License:** MIT License
- **Copyright:** Copyright (c) 2026 Zara Zhang
- **Location:** Color palettes, typography pairings, and layout mappings in `engine/beautiful_templates.py` (34 templates integrated as `bht_*`).

