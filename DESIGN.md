# DESIGN.md — Presentation Studio

Canonical design system for the Presentation Studio local web app (`app/templates/index.html`, `app/static/studio.css`, `app/static/studio.js`). All visual literals in UI code map directly to the roles below.

## Direction

- **Product:** Public-ready presentation studio (**Presentation Studio**) that converts organization metadata, sorted team rosters, custom logos, scripts, and templates into ready-to-present PPTX, PDF, and Word deliverables.
- **Character:** `editorial, exact, unhurried`.
- **World:** Drafting paper, hairline rules, and a 16:9 slide light-table.
- **Moment:** The live interactive 16:9 Slide Stage Preview on the right pane displaying the selected template palette (8 built-in templates or custom `.pptx`/`.pdf`), uploaded logo, sorted team roster, and palette-matched GPU motion diagrams when Animation is ON.
- **Signature detail:** A 16:9 Slide Ruler and QA Status Strip pinned beneath the slide stage showing aspect ratio, slide word count, palette swatches, animation state, and live audit status.
- **Anti-qualities:** No purple gradients, no neon chrome glows, no glassmorphism, no emoji icons, no uppercase tracked eyebrows, no hype copy, no `transition: all`.

## Fonts

- **UI sans (`--font-ui`):** `'Segoe UI', system-ui, -apple-system, sans-serif` — weights `400`, `500`, `600`.
- **Slide preview serif (`--font-slide`):** `'Cambria', Georgia, 'Times New Roman', serif` — weights `400`, `600`.
- **Data / ID mono (`--font-mono`):** `'Cascadia Mono', Consolas, 'Courier New', monospace` — `tabular-nums` for student IDs, slide counts, aspect ratio, and file sizes.

## Type scale

| Role | Size | Line height | Weight | Usage |
| --- | --- | --- | --- | --- |
| Brand title | `15px` | `1.2` | `600` | Top bar wordmark |
| Section heading | `15px` | `1.3` | `600` | Workbench sections (`Academic and team`, `Topic and script`, etc.) |
| Body / input | `13px` | `1.45` | `400` | Inputs, buttons, selects, template titles |
| Label | `12px` | `1.35` | `500` | Field labels (sentence case, never all-caps tracked) |
| Meta / caption | `12px` | `1.35` | `400` | Counts, ruler strip, helper hints (only where informative) |
| Slide heading | `22px`–`28px` | `1.15` | `600` | Inside 16:9 scaled slide preview |

## Color

Two cohesive themes share one unified surface hierarchy — **upper bar, left sidebar, and main workspace all share `--bg-canvas`**, separated only by `1px solid var(--border)` hairlines (no floating box-in-box cards). Default theme is **Dark** (`[data-theme="dark"]`); users can switch anytime via the header toggle (persisted to `localStorage`).

### Dark Theme (Default — `[data-theme="dark"]`)

| Token | Hex / Value | Role |
| --- | --- | --- |
| `--bg-canvas` | `#111214` | Unified top bar, sidebar, and workspace canvas |
| `--bg-surface` | `#181A1E` | Inputs, popovers, editor panels, secondary buttons |
| `--bg-well` | `#16181C` | Recessed 16:9 stage light-table and ruler strip |
| `--bg-hover` | `#202329` | Subtle hover surface |
| `--border` | `#25282F` | Quiet hairline dividers |
| `--border-strong` | `#343842` | Control boundaries and popovers |
| `--text-primary` | `#F2F3F5` | Primary ink |
| `--text-secondary` | `#A8ADB8` | Secondary labels and body |
| `--text-muted` | `#7C828F` | Meta, placeholders, inactive tabs |
| `--accent` | `#3B63F6` | Primary action, selection ring, active focus |

### Light Theme (`[data-theme="light"]`)

| Token | Hex / Value | Role |
| --- | --- | --- |
| `--bg-canvas` | `#F7F6F3` | Unified top bar, sidebar, and workspace canvas |
| `--bg-surface` | `#FFFFFF` | Inputs, popovers, editor panels, secondary buttons |
| `--bg-well` | `#EFECE6` | Recessed 16:9 stage light-table and ruler strip |
| `--border` | `#E2DFD8` | Quiet hairline dividers |
| `--border-strong` | `#CCC8BE` | Control boundaries and popovers |
| `--text-primary` | `#181715` | Primary ink |
| `--text-secondary` | `#4F4D47` | Secondary labels and body |
| `--text-muted` | `#6E6B63` | Meta, placeholders, inactive tabs |
| `--accent` | `#213EC7` | Primary action, selection ring, active focus |

## Spacing

Strict `4px` grid: `0 / 4 / 8 / 12 / 16 / 20 / 24 / 32`.
- Control internal padding: `8px 12px` (`10px 16px` for primary buttons).
- Sibling gap within a group: `8px`–`12px`.
- Gap between form groups: `20px`.
- Card padding: `20px` (always >= internal gaps).
- Workbench outer padding: `24px`.

## Radii

- Controls, inputs, buttons: `--r-control: 8px`.
- Cards, template tiles, dropzone, download items: `--r-card: 12px`.
- Stage frame panel: `--r-panel: 16px`.
- Nested rule: inner radius = outer radius minus padding (minimum `4px`).

## Icons

Single inline Lucide-style SVG set: `16px × 16px`, `viewBox="0 0 24 24"`, `fill="none"`, `stroke="currentColor"`, `stroke-width="1.5"`, `stroke-linecap="round"`, `stroke-linejoin="round"`. Icons inherit their text role colour and pair with an `8px` gap beside labels.

## Layout

- Full-bleed `100vh` desktop split layout with **zero side gutters**:
  - Quiet `52px` top bar sharing `--bg-canvas` with the Presentation Studio mark, quick presets (`University`, `School`, `Real pitch`), Light/Dark theme toggle, optional BYOK `AI key` popover (session-only, never stored on disk), active template pill, `Reset`, and primary action (`Generate deliverables`).
  - `440px` independently scrollable left inspector sidebar sharing `--bg-canvas`, separated by a crisp `1px solid var(--border)` vertical rule and section hairlines (Organization/Team + custom logo uploader, Topic/Script, 8 built-in templates + custom `.pptx`/`.pdf` dropzone, Outputs + collapsible QA report disclosure).
  - `1fr` right live 16:9 stage workspace sharing `--bg-canvas`, centering the recessed light-table (`--bg-well`), 3-tab switcher (`Slide stage` | `Edit slide` | `Script`), WYSIWYG slide canvas, and ruler strip.
- LocalStorage autosave preserves drafts and theme preference across reloads (excluding optional Gemini API keys), paired with a quiet `Reset` action.
- Responsive breakpoint at `1024px`: stacks into single vertical scrolling column so narrow windows never clip or overflow.

## Built-in Templates (8)

1. `colophon` — Colophon archival (warm cream `#F6F1E4`, cobalt/emerald, Cambria/Arial)
2. `rubric_white` — Rubric white (pure white `#FFFFFF`, cobalt/emerald, Cambria/Arial)
3. `exploded` — Engineering blueprint (light stone `#F6F5F0`, cobalt/green, Arial/Arial)
4. `oxford_slate` — Oxford slate (cool paper `#F8F9FB`, navy/teal, Georgia/Arial)
5. `cambridge_sage` — Cambridge sage (botanical neutral `#F4F7F4`, forest/navy, Cambria/Arial)
6. `monograph_ink` — Monograph ink (off-white `#FAF9F7`, charcoal/crimson, Georgia/Arial)
7. `executive_sand` — Executive warm (sand `#FAF8F5`, slate navy/amber, Georgia/Arial)
8. `nordic_frost` — Nordic technical (frost `#F5F7FA`, steel blue/teal, Arial/Arial)

## Motion

Adopted from `better-design` `assets/motion/interaction-kit.css` and `interaction-kit.js`:
- `--ui-press-down: 80ms`, `--ui-release: 520ms`, `--ui-hover: 200ms`, `--ui-focus: 160ms`, `--ui-state: 260ms`.
- `--ui-focus-ring: #213EC7`, `--ui-switch-on: #146C38`, `--ui-check-on: #213EC7`.
- Every interactive control gets three-layer press feedback, sliding segmented indicators, state-locked pending/done buttons, and reduced-motion fallbacks. Never `transition: all`.

## Voice and Copy

- Sentence case everywhere.
- Short, factual labels (`University`, `Generate deliverables`, `Add member`).
- No exclamation marks, no greetings, no hype words (`AI-powered`, `seamless`, `magic`, `unlock`).
- Trailing periods omitted on labels, buttons, headings, and captions.
