"""Reusable Presentation Engine for decks and Presentation Studio."""

from .theme import THEMES, PresentationTheme, get_theme
from .presenton_client import generate_via_presenton
from .pptx_core import (
    create_deck,
    set_slide_bg,
    apply_morph_transition,
    add_line,
    add_box,
    add_textbox,
    add_header_chrome,
    add_speaker_notes,
    generate_stencil_mask,
    apply_soft_shadow,
    apply_3d_perspective_tilt,
    add_accordion_circle,
)

_GPU_EXPORTS = frozenset({
    "gpu_info",
    "render_shader_gif",
    "render_progress_bar_gif",
    "render_wave_demo_gif",
})


def __getattr__(name: str):
    if name in _GPU_EXPORTS:
        from . import gpu_renderer
        return getattr(gpu_renderer, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = [
    "THEMES",
    "PresentationTheme",
    "get_theme",
    "create_deck",
    "set_slide_bg",
    "apply_morph_transition",
    "add_line",
    "add_box",
    "add_textbox",
    "add_header_chrome",
    "add_speaker_notes",
    "generate_stencil_mask",
    "apply_soft_shadow",
    "apply_3d_perspective_tilt",
    "add_accordion_circle",
    "gpu_info",
    "render_shader_gif",
    "render_progress_bar_gif",
    "render_wave_demo_gif",
    "generate_via_presenton",
]
