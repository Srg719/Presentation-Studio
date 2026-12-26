# Animated Presentation Materials Catalog

Reusable, lightweight, background-matched (`#F6F1E4`) GIFs generated with the **NVIDIA GT 1030 (`moderngl`)** and zero-dither Pillow rendering.

## Quick Python Usage

```python
from engine.motion_kit import add_motion_plate, build_kpi_chart_gif, build_pipeline_gif

# Insert any catalog asset onto a python-pptx slide:
add_motion_plate(slide, "neural_network", x=6.80, y=1.65, w=5.95, h=3.70, morph_name="!!plate_nn")
add_motion_plate(slide, "bar_cobalt_cyan", x=0.55, y=0.26, w=6.10, h=0.06, morph_name="!!progress_fill")
```

## Assets

| Key | File | Size | Resolution | Category | Best Courses | Description |
|---|---|---|---|---|---|---|
| `bar_cobalt_cyan` | `bar_cobalt_cyan.gif` | 131 KB | 1200x16 | Neon Chrome | All Courses | Cobalt -> cyan -> emerald colour-swapping top progress bar (GPU). |
| `bar_emerald_lime` | `bar_emerald_lime.gif` | 128 KB | 1200x16 | Neon Chrome | Biology / Physics / GED | Emerald -> olive -> teal colour-swapping top progress bar (GPU). |
| `bar_navy_indigo` | `bar_navy_indigo.gif` | 133 KB | 1200x16 | Neon Chrome | CSE / Cyber / Formal | Deep navy -> cobalt -> sky colour-swapping top progress bar (GPU). |
| `rail_vertical_cobalt` | `rail_vertical_cobalt.gif` | 52 KB | 14x560 | Neon Chrome | All Courses | Vertical neon margin rail for bullet columns (GPU). |
| `divider_shimmer` | `divider_shimmer_rule.gif` | 24 KB | 1200x10 | Neon Chrome | All Courses | Subtle horizontal shimmer section divider rule (GPU). |
| `badge_live_pulse` | `badge_live_pulse.gif` | 26 KB | 96x96 | Universal UI | Demos / Hackathons / Live Labs | Clean cobalt/emerald pulsing status dot badge on #F6F1E4. |
| `title_thank_you` | `title_thank_you_clean.gif` | 53 KB | 960x220 | Universal UI | All Courses | Crisp cobalt 'Thank You' finale plate with sweeping gradient bar. |
| `neural_network` | `anim_neural_network.gif` | 381 KB | 900x560 | Domain Diagram | AI / ML / Deep Learning | 4-layer neural network with GPU synaptic pulses & layer labels. |
| `bci_eeg` | `anim_bci_eeg_waves.gif` | 588 KB | 900x560 | Domain Diagram | BCI / Signals / Neuroscience | 3-channel animated EEG traces (Alpha / Beta / Gamma) with sweep cursor (GPU). |
| `cyber_radar` | `anim_cyber_shield_scan.gif` | 308 KB | 900x560 | Domain Diagram | Cybersecurity / Networks | Editorial radar sweep with concentric rings, ping blips & telemetry (GPU). |
| `system_pipeline` | `anim_system_pipeline.gif` | 55 KB | 900x560 | Domain Diagram | CSE / ML Ops / Software Eng. | 4-stage architecture pipeline (DATA -> MODEL -> VERIFY -> DEPLOY) with packet flow. |
| `kpi_bars` | `anim_kpi_bar_growth.gif` | 67 KB | 900x560 | Domain Diagram | All Research / Benchmarks | Smoothly rising 4-bar benchmark chart with live percentages. |
| `sorting_dsa` | `anim_sorting_bars.gif` | 87 KB | 900x560 | Domain Diagram | CSE / DSA / Competitive Programming | Step-by-step animated sorting comparisons, swaps, and sorted emerald bars. |
| `econ_supply_demand` | `anim_supply_demand_curve.gif` | 70 KB | 900x560 | Domain Diagram | ECO0311101 (Economics) | Animated demand curve shift (D1 -> D2) moving equilibrium from E1 to E2. |
