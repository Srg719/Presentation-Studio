# Presentation Studio

A native Windows desktop studio that turns a topic brief, lecture notes, team roster, and branding into presentation-ready **PowerPoint (`.pptx`)**, **PDF (`.pdf`)**, and **Word speaking guide (`.docx`)** packages — with a **review-first Gemini/ChatGPT workflow**, **40 built-in templates**, **1,512 offline vector icons**, and automated **QA auditing**.

> Runs as a standalone Windows desktop app via Microsoft Edge WebView2 (no external browser tabs, no console window, and no Python installation required for end users).

![Presentation Studio — Dark Mode Live Slide Stage](docs/screenshots/01_studio_dark_stage.png)

---

## Screenshots

### `Review all` Pre-Export Workspace
Inspect and edit every slide's title, bullets, and spoken script beside its live visual thumbnail before exporting. Regenerate with AI, upload a custom image, or jump straight to the slide editor.

![Review all pre-export workspace](docs/screenshots/02_review_all.png)

### 40 Built-in Templates & Custom Color Studio
Switch between 6 structural architectures and 34 visual templates (`bht_*`), filter by category, search live, or customize colors with instant palette-matched diagram re-tinting.

![40 built-in templates and custom color presets](docs/screenshots/03_templates_and_colors.png)

### Light Theme & Slide Visual Studio
Clean Light mode featuring per-slide editing, layout and presenter overrides, and 1,512 bundled offline Phosphor Bold vector icons.

![Light theme and vector icon picker](docs/screenshots/04_studio_light_theme.png)

---

## Key Features

- **40 Built-in Templates + Custom Color Studio:** 6 core structural architectures (`Classic Editorial`, `Bento Grid`, `Executive Cards`, `Wrapped Spotlight`, `Swiss Minimal`, `Studio Frame`) plus 34 MIT-licensed visual templates (`bht_*`), category filters, live search, 10 color presets, 7-role custom color pickers, and custom `.pptx` / `.pdf` template uploads.
- **Review-First AI Script Generation (`1. Generate script with AI`):** Guided script brief (key points/subtopics, presentation tone, and extra instructions) backed strictly by your connected **Gemini** or **ChatGPT** API key (never silently falls back to generic filler text). Drafts concise, direct-voice British English slides and natural spoken notes.
- **Review-First AI Visuals or Manual Upload (`2. Generate all AI slide images`):** Batch-generate palette-matched slide illustrations via Gemini or ChatGPT with real-time NDJSON progress streaming, or upload your own images per slide — zero silent watermarked or off-topic web photo fallbacks.
- **Dedicated `Review all` Pre-Export Workspace:** Inspect and edit every content slide's title, bullets, and spoken script beside its live visual thumbnail. Regenerate an AI image, upload a custom image, or open a slide in the full editor before clicking **Generate final presentation**.
- **Offline Assets & Zero-GPU Support:** Includes 1,512 bundled **Phosphor Bold** SVG vector icons (tinted to your active palette) and lightweight palette-matched looping motion diagrams (`assets/motion_kit/`), plus **PDF / DOCX / TXT / MD** note import directly into slides.
- **Native PowerPoint Morph & Triple Export:** Exports clean 16:9 **`.pptx`** (with optional `p159:morph` transitions, neon progress rail, embedded speaker notes, Credits, References, Q&A/Viva, and Finale slides), high-resolution **`.pdf`**, and formatted **`.docx`** speaking guide with time budgets and presenter ranges.
- **Automated QA Auditor (`engine/qa_audit.py`):** Every PPTX export is automatically checked for structural integrity, Morph XML validity, font/size consistency, and orphan `!!` shape pairs.
- **Full Customization Suite:** 8 rubric-safe font families, heading/body pt sliders, roster sorting (Manual, ID asc/desc, Name A–Z/Z–A), custom organization logo placement, add/duplicate/reorder/delete/reset slides, per-slide layout and presenter overrides, Dark & Light themes, and live draft autosave.

---

## Download (Windows 10 / 11)

Grab the portable release archive from [**GitHub Releases (`v1.0.0`)**](https://github.com/Srg719/Presentation-Studio/releases/tag/v1.0.0):

1. Download and unzip `Presentation_Studio_Windows.zip`.
2. Double-click `Presentation_Studio.exe` inside the extracted `Presentation_Studio` folder.
3. Generated decks are saved to `pptx_output\` right beside the executable (with built-in **Open**, **Save as**, and **Open folder** buttons).

---

## Run From Source (PowerShell)

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Launch in browser mode (http://127.0.0.1:5055)
.\launch_studio.ps1
```

Or launch the native desktop window directly:

```powershell
.\.venv\Scripts\python.exe app\desktop_launcher.py
```

---

## Build Standalone Windows `.exe`

```powershell
.\scripts\build_exe.ps1
```

Produces:
- `dist\Presentation_Studio\Presentation_Studio.exe`
- `dist\Presentation_Studio_Windows.zip`

Build caches (`PIP_CACHE_DIR`, `PYINSTALLER_CONFIG_DIR`) stay local to the repository directory.

---

## Run Automated Tests

```powershell
.\.venv\Scripts\python.exe scripts\test_studio_app.py
```

Covers template resolution (all 40 templates), dynamic GIF palette re-tinting, custom logo/template/image uploads, SSRF and traversal guards, strict AI key gates (`400` without key), NDJSON progress streaming (`/api/generate-stream` and `/api/generate-deck-images-stream`), document import (`PDF`/`DOCX`/`MD`), offline icon rendering, Morph XML QA auditing, and reviewed export fidelity (**20/20 checks passing**).

---

## Privacy & Security

- **Session-only API keys:** Gemini, ChatGPT (OpenAI), and compatible custom endpoint URLs are held strictly in browser session memory for requests you trigger — never persisted to `localStorage`, logged, or written to disk.
- **SSRF & path traversal protection:** Custom AI endpoint URLs are validated as public `https://` hosts; Wikimedia downloads are strictly host-allowlisted; upload and download routes validate filenames and paths.

---

## Project Structure

```text
app/                Flask API server, native WebView2 launcher, HTML/CSS/JS studio UI
engine/             Slide planner, 40 templates, AI script/image clients, icon & doc studios, QA auditor
assets/icons/       1,512 bundled Phosphor Bold SVG icons
assets/motion_kit/  Palette-matched looping GIF diagrams and progress bars
scripts/            Build script (build_exe.ps1), icon generator, and automated test suite
DESIGN.md           UI tokens, typography, and layout architecture
THIRD_PARTY_NOTICES.md  Attribution for Presenton, Phosphor Icons, and beautiful-html-templates
```

---

## Attribution & License

Released under the [MIT License](LICENSE). See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for open-source attributions (`Presenton`, `Phosphor Icons`, and `beautiful-html-templates`).
