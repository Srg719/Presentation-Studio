"""Design tokens for Colophon Archival, Exploded View Blueprint, and Rubric-Safe White themes."""

from dataclasses import dataclass
from pptx.dml.color import RGBColor


def _rgb(hex_str: str) -> RGBColor:
    h = hex_str.lstrip("#")
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


@dataclass(frozen=True)
class PresentationTheme:
    key: str
    display_name: str
    canvas_hex: str
    panel_hex: str
    blue_pale_hex: str
    green_pale_hex: str
    ink_hex: str
    blue_hex: str
    green_hex: str
    accent_rule_hex: str
    hairline_hex: str
    muted_hex: str
    title_font: str = "Cambria"
    body_font: str = "Arial"
    mono_font: str = "Courier New"
    title_pt: int = 36
    body_pt: int = 24

    @property
    def canvas(self) -> RGBColor:
        return _rgb(self.canvas_hex)

    @property
    def panel(self) -> RGBColor:
        return _rgb(self.panel_hex)

    @property
    def blue_pale(self) -> RGBColor:
        return _rgb(self.blue_pale_hex)

    @property
    def green_pale(self) -> RGBColor:
        return _rgb(self.green_pale_hex)

    @property
    def ink(self) -> RGBColor:
        return _rgb(self.ink_hex)

    @property
    def blue(self) -> RGBColor:
        return _rgb(self.blue_hex)

    @property
    def green(self) -> RGBColor:
        return _rgb(self.green_hex)

    @property
    def accent_rule(self) -> RGBColor:
        return _rgb(self.accent_rule_hex)

    @property
    def hairline(self) -> RGBColor:
        return _rgb(self.hairline_hex)

    @property
    def muted(self) -> RGBColor:
        return _rgb(self.muted_hex)


THEMES: dict[str, PresentationTheme] = {
    "colophon": PresentationTheme(
        key="colophon",
        display_name="Colophon Archival Editorial",
        canvas_hex="#F6F1E4",
        panel_hex="#EDE6D4",
        blue_pale_hex="#DCE3FB",
        green_pale_hex="#D6EEDE",
        ink_hex="#1B1A17",
        blue_hex="#2743D8",
        green_hex="#146C38",
        accent_rule_hex="#82B11C",
        hairline_hex="#B6A98E",
        muted_hex="#5E5A50",
        title_font="Cambria",
        body_font="Arial",
        mono_font="Courier New",
        title_pt=36,
        body_pt=24,
    ),
    "exploded": PresentationTheme(
        key="exploded",
        display_name="Exploded View Engineering Blueprint",
        canvas_hex="#F6F5F0",
        panel_hex="#ECEBE4",
        blue_pale_hex="#DCE3FB",
        green_pale_hex="#D6EEDE",
        ink_hex="#1C1E26",
        blue_hex="#2743D8",
        green_hex="#15803D",
        accent_rule_hex="#2743D8",
        hairline_hex="#9C9EA8",
        muted_hex="#5B5F6E",
        title_font="Arial",
        body_font="Arial",
        mono_font="Courier New",
        title_pt=36,
        body_pt=24,
    ),
    "rubric_white": PresentationTheme(
        key="rubric_white",
        display_name="Rubric-Safe Pure White Academic",
        canvas_hex="#FFFFFF",
        panel_hex="#F4F6FA",
        blue_pale_hex="#DCE3FB",
        green_pale_hex="#D6EEDE",
        ink_hex="#1B1A17",
        blue_hex="#2743D8",
        green_hex="#146C38",
        accent_rule_hex="#146C38",
        hairline_hex="#9C9EA8",
        muted_hex="#5B5F6E",
        title_font="Cambria",
        body_font="Arial",
        mono_font="Courier New",
        title_pt=36,
        body_pt=24,
    ),
}


def get_theme(key: str) -> PresentationTheme:
    k = key.strip().lower()
    if k not in THEMES:
        valid = ", ".join(sorted(THEMES.keys()))
        raise ValueError(f"Unknown theme '{key}'. Choose from: {valid}")
    return THEMES[k]
