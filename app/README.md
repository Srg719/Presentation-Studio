# Presentation Studio

Local web studio for turning organization metadata, sorted team rosters, custom logos, scripts, and templates into presentation-ready **PowerPoint (`.pptx`)**, **PDF (`.pdf`)**, and **Word speaking guide (`.docx`)** packages.

## Features

- **40 built-in templates + 10 color presets & custom color pickers:** 6 core structural architectures (`Classic Editorial`, `Bento Grid`, `Executive Cards`, `Wrapped Spotlight`, `Swiss Minimal`, `Studio Frame`) plus 34 MIT-licensed visual templates (`bht_*`), category filters, live search, and custom `.pptx` / `.pdf` template uploads.
- **Review-First Gemini / ChatGPT Script & Image Workflow:** Connect Gemini or ChatGPT in **AI connect** (session-only memory) to run **`1. Generate script with AI`** (with guided key points, tone, and extra instructions) and **`2. Generate all AI slide images`** (NDJSON progress stream), then review and edit every slide side-by-side inside the **`Review all`** tab before final export. No silent generic filler text or watermarked web photo fallbacks. Also includes **1,512 offline Phosphor Bold vector icons**, **PDF/DOCX/TXT/MD** note import, and per-slide image uploads (`.png/.jpg/.jpeg/.webp/.gif`).
- **Dynamic palette-matched diagrams:** Motion diagrams automatically re-tint their canvas and panel colours to match the active template in both the live browser stage and exported PPTX/PDF deliverables.
- **Custom logo placement:** Upload any `.png`, `.jpg`, `.jpeg`, or `.webp` organization logo; Presentation Studio fits it proportionally onto the Cover and Credits slides.
- **Live 16:9 stage and inline editing:** Preview every slide in real time, switch to `Edit slide` to customise titles, bullet points, motion diagrams, and spoken scripts, or review speaker notes under `Script`.
- **Quick presets and draft autosave:** Jump between `University`, `School`, and `Real pitch` presets. Drafts autosave to browser `localStorage` with a one-click `Reset` control.
- **Flexible script generation:** Write your own script (`---` or blank-line separated) or generate structured scripts tuned by presentation level and vocabulary tier. Optionally pass a session-only **Gemini API key** (`AI key` popover).
- **Roster sorting:** Reorder presenters manually or sort by ID ascending/descending or Name A–Z/Z–A; slides divide evenly across members.
- **Animation toggle:** Export with native PowerPoint Morph transitions (`p159:morph`), progress rail, and looping diagrams (`Animation ON`), or crisp static PNGs (`Static mode`).
- **Complete Customization Suite (4 collapsible drawers):**
  - *Deck structure & extra slides:* toggle Credits, References/Bibliography, Q&A/Viva Defense, custom Finale text, and embedded PPTX Speaker Notes.
  - *Typography & rubric fonts:* 8 font families (`Cambria`, `Georgia`, `Times New Roman`, `Calibri`, `Arial`, `Segoe UI`, `Trebuchet MS`, `Verdana`) + heading/body pt sliders (`24–44pt` / `13–26pt`).
  - *Motion & slide chrome:* progress bar style (`Auto`, `Cobalt→Cyan`, `Emerald→Lime`, `Navy→Indigo`, `Solid`, `Hidden`), Morph speed (`0.6s`, `1.1s`, `1.6s`), presenter badge / caption / slide-number toggles, and custom footer text.
  - *Export & speaking guide:* custom filename, target presentation duration timer (auto-split per presenter), 0/3/5 Q&A prompts, and British English delivery/pronunciation notes.
  - *Per-slide power controls:* Add, Duplicate, Reorder (`↑`/`↓`), Delete, Reset, per-slide layout override (incl. `Focused Text Only`), and per-slide presenter assignment.
- **Built-in QA audit:** Every PPTX export runs `engine/qa_audit.py` and attaches a collapsible QA report right beneath the download shelf.

## Quick Start (Windows PowerShell)

```powershell
# Launch Presentation Studio and open http://127.0.0.1:5055 automatically
.\launch_studio.ps1
```

Or start the Flask server directly:

```powershell
.\.venv\Scripts\python.exe app\server.py
```

## Build Standalone Windows `.exe`

Build a portable, shareable `--onedir` package ready for GitHub Releases (no Python install required on end-user PCs; avoids unpacking temp files onto `C:`):

```powershell
.\scripts\build_exe.ps1
```

Outputs:
- Executable: `dist\Presentation_Studio\Presentation_Studio.exe`
- Release archive: `dist\Presentation_Studio_Windows.zip`

All build caches, temporary work directories, and outputs stay inside `E:`. End users can unzip and double-click `Presentation_Studio.exe` — it opens as a **native Windows desktop app** (Microsoft Edge WebView2, no external browser tab, no black console window) with built-in **Open**, **Save as**, and **Open folder** actions. Generated decks are also saved right next to the executable in `pptx_output\`.

## Run Automated Tests

```powershell
.\.venv\Scripts\python.exe scripts\test_studio_app.py
```

## Architecture

- `app/server.py` — Flask API & static file server (`127.0.0.1:5055`)
- `app/templates/index.html`, `app/static/studio.css`, `app/static/studio.js` — Two-pane studio UI aligned to [`DESIGN.md`](../DESIGN.md)
- `engine/deck_studio.py` — Template registry, palette GIF/PNG re-tinting cache, logo placement, slide planner, overrides, and PPTX/PDF/DOCX exporters
- `engine/motion_kit.py` — Reusable domain diagrams and progress chrome assets
- `engine/qa_audit.py` — Automated structural, font, and Morph XML audit

## API Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/templates` | List built-in templates, motion catalog, and level options |
| `POST` | `/api/upload-template` | Inspect and stage a custom `.pptx` or `.pdf` template |
| `POST` | `/api/upload-logo` | Validate and stage a `.png`/`.jpg`/`.webp` logo |
| `POST` | `/api/import-document` | Extract headings and points from a `.pdf`, `.docx`, `.txt`, or `.md` file |
| `POST` | `/api/draft-ai-slides` | Draft structured slides and spoken notes strictly via connected Gemini/ChatGPT (`400` if no key) |
| `POST` | `/api/generate-deck-images-stream` | Stream NDJSON progress while generating AI images for slides (`400` if no key) |
| `GET` | `/api/search-icons?q=` | Search 1,512 offline Phosphor Bold vector icons |
| `POST` | `/api/render-icon` | Render a palette-matched vector icon plate onto a slide |
| `POST` | `/api/generate-image` | Generate a single slide visual strictly via connected Gemini/ChatGPT (`400` if no key) |
| `POST` | `/api/generate-stream` | Stream NDJSON progress while building PPTX/PDF/DOCX deliverables |
| `GET` | `/api/search-images?q=` | Search Wikimedia Commons photos and scientific diagrams |
| `POST` | `/api/import-image` | Download a validated Wikimedia Commons thumbnail (SSRF-allowlisted) |
| `POST` | `/api/upload-slide-image` | Validate and stage a per-slide `.png`/`.jpg`/`.jpeg`/`.webp`/`.gif` visual |
| `GET` | `/uploads-slide-images/<filename>` | Serve staged per-slide images with traversal protection |
| `GET` | `/api/motion-asset/<key>` | Serve cached palette-tinted GIF (`anim=1`) or PNG (`anim=0`) |
| `POST` | `/api/preview-plan` | Build normalized slide plan for live stage & editor |
| `POST` | `/api/generate` | Generate PPTX, PDF, and/or Word deliverables into `pptx_output/` |
| `GET` | `/api/download/<filename>` | Download a generated deliverable with traversal protection |

## Privacy Note

When using the optional **AI connect** panel, your Gemini / ChatGPT (OpenAI) API keys and custom endpoint URLs are held strictly in browser session memory for requests you trigger. They are **never** written to `localStorage`, logged by the server, or saved to disk. Custom endpoint URLs are validated as public `https://` hosts to prevent SSRF.
