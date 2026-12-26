"""Core python-pptx primitives: 16:9 setup, native Morph XML, chrome, and stencil masks."""

from pathlib import Path
from typing import Optional

from lxml import etree
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from .theme import PresentationTheme

SLIDE_W_IN = 13.333
SLIDE_H_IN = 7.500


def create_deck() -> Presentation:
    """Create a blank 16:9 widescreen Presentation (13.333 x 7.5 in)."""
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W_IN)
    prs.slide_height = Inches(SLIDE_H_IN)
    return prs


def set_slide_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def apply_morph_transition(slide, duration_ms: int = 1100, is_opening_slide: bool = False) -> None:
    """Inject ECMA-376 compliant PowerPoint Morph transition (`p159:morph`) with Fade fallback."""
    sld = slide._element
    ns_p = "http://schemas.openxmlformats.org/presentationml/2006/main"
    ns_mc = "http://schemas.openxmlformats.org/markup-compatibility/2006"

    for old in list(sld.findall(f"{{{ns_p}}}transition")) + list(sld.findall(f"{{{ns_mc}}}AlternateContent")):
        sld.remove(old)

    if is_opening_slide:
        xml_str = (
            f'<p:transition xmlns:p="{ns_p}" '
            f'xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main" '
            f'spd="slow" p14:dur="1400">'
            f'<p:fade thruBlk="0"/>'
            f'</p:transition>'
        )
    else:
        xml_str = (
            f'<mc:AlternateContent xmlns:mc="{ns_mc}">'
            f'  <mc:Choice xmlns:p159="http://schemas.microsoft.com/office/powerpoint/2015/09/main" Requires="p159">'
            f'    <p:transition xmlns:p="{ns_p}" '
            f'      xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main" '
            f'      spd="slow" p14:dur="{duration_ms}">'
            f'      <p159:morph option="byObject"/>'
            f'    </p:transition>'
            f'  </mc:Choice>'
            f'  <mc:Fallback>'
            f'    <p:transition xmlns:p="{ns_p}" spd="slow">'
            f'      <p:fade/>'
            f'    </p:transition>'
            f'  </mc:Fallback>'
            f'</mc:AlternateContent>'
        )

    trans_el = etree.fromstring(xml_str)
    timing = sld.find(f"{{{ns_p}}}timing")
    if timing is not None:
        sld.insert(list(sld).index(timing), trans_el)
    else:
        sld.append(trans_el)


def add_line(
    slide,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    color: RGBColor,
    width_pt: float = 0.75,
    morph_name: Optional[str] = None,
):
    connector = slide.shapes.add_connector(1, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    connector.line.color.rgb = color
    connector.line.width = Pt(width_pt)
    connector.shadow.inherit = False
    if morph_name:
        connector.name = morph_name
    return connector


def add_box(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    fill_rgb: Optional[RGBColor] = None,
    border_rgb: Optional[RGBColor] = None,
    border_pt: float = 0.75,
    morph_name: Optional[str] = None,
):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.shadow.inherit = False
    if fill_rgb is not None:
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill_rgb
    else:
        shape.fill.background()
    if border_rgb is not None and border_pt > 0:
        shape.line.color.rgb = border_rgb
        shape.line.width = Pt(border_pt)
    else:
        shape.line.fill.background()
    if morph_name:
        shape.name = morph_name
    return shape


def add_textbox(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    font_name: str = "Arial",
    font_pt: int = 24,
    color: Optional[RGBColor] = None,
    bold: bool = False,
    italic: bool = False,
    align=PP_ALIGN.LEFT,
    valign=MSO_ANCHOR.TOP,
    morph_name: Optional[str] = None,
):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.05)
    tf.margin_right = Inches(0.05)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)

    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = font_name
    run.font.size = Pt(font_pt)
    run.font.bold = bold
    run.font.italic = italic
    if color is not None:
        run.font.color.rgb = color
    if morph_name:
        tb.name = morph_name
    return tb


def add_header_chrome(
    slide,
    theme: PresentationTheme,
    slide_num: int,
    total_slides: int,
    section_tag: str,
    title_text: str,
    member_label: Optional[str] = None,
    two_col_seam: bool = True,
) -> None:
    """Apply editorial canvas, Morph progress rail, ruled title header, and optional two-column seam."""
    set_slide_bg(slide, theme.canvas)

    # Top Morph Progress Rail (prefers SRG's signature neon colour-swapping GIF bar + node)
    total_w = 12.23
    prog_w = max(0.25, total_w * (slide_num / max(1, total_slides)))
    add_box(slide, 0.55, 0.26, total_w, 0.060, fill_rgb=theme.panel, border_rgb=None, morph_name="!!progress_track")
    root_assets = Path(__file__).resolve().parent.parent / "assets"
    neon_bar = root_assets / "anim_4k_progress_bar.gif"
    neon_node = root_assets / "anim_4k_progress_node.gif"
    if neon_bar.exists():
        p_fill = slide.shapes.add_picture(str(neon_bar), Inches(0.55), Inches(0.26), width=Inches(prog_w), height=Inches(0.060))
        p_fill.name = "!!progress_fill"
    else:
        add_box(slide, 0.55, 0.26, prog_w, 0.060, fill_rgb=theme.accent_rule, border_rgb=None, morph_name="!!progress_fill")
    if neon_node.exists():
        p_node = slide.shapes.add_picture(str(neon_node), Inches(0.55 + prog_w - 0.12), Inches(0.17), width=Inches(0.24), height=Inches(0.24))
        p_node.name = "!!progress_node"
    else:
        add_box(
            slide,
            0.55 + prog_w - 0.06,
            0.22,
            0.12,
            0.135,
            fill_rgb=theme.blue,
            border_rgb=None,
            morph_name="!!progress_node",
        )

    # Eyebrow tag + optional presenter pill
    add_textbox(
        slide,
        0.55,
        0.40,
        8.5,
        0.30,
        f"{section_tag.upper()}  //  SLIDE {slide_num:02d} OF {total_slides:02d}",
        font_name=theme.mono_font,
        font_pt=11,
        color=theme.muted,
        bold=True,
    )

    if member_label:
        badge = add_box(
            slide,
            10.58,
            0.38,
            2.20,
            0.34,
            fill_rgb=theme.blue_pale,
            border_rgb=theme.blue,
            border_pt=0.75,
            morph_name="!!member_badge",
        )
        tf = badge.text_frame
        tf.word_wrap = False
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = member_label.upper()
        r.font.name = theme.mono_font
        r.font.size = Pt(11)
        r.font.bold = True
        r.font.color.rgb = theme.blue

    # Ruled Title Header
    add_textbox(
        slide,
        0.55,
        0.72,
        12.23,
        0.65,
        title_text,
        font_name=theme.title_font,
        font_pt=theme.title_pt,
        color=theme.blue,
        bold=True,
    )
    add_line(slide, 0.55, 1.42, 12.78, 1.42, theme.hairline, width_pt=0.75, morph_name="!!header_rule")

    # Optional Open-Book Two-Column Gutter Seam
    if two_col_seam:
        add_line(slide, 6.666, 1.60, 6.666, 7.05, theme.hairline, width_pt=0.75, morph_name="!!center_seam")


def add_speaker_notes(slide, notes_text: str) -> None:
    notes_slide = slide.notes_slide
    notes_slide.notes_text_frame.text = notes_text.strip()


def generate_stencil_mask(
    output_path: Path,
    lines: list[str],
    bg_hex: str = "#F6F1E4",
    size: tuple[int, int] = (1920, 1080),
    font_size: int = 190,
) -> Path:
    """Render an HD RGBA stencil mask with alpha=0 punched text cutouts for Reverse-Slide Morph."""
    h = bg_hex.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)

    img = Image.new("RGBA", size, (r, g, b, 255))
    alpha_mask = Image.new("L", size, 255)
    draw = ImageDraw.Draw(alpha_mask)

    font = None
    for candidate in ["arialbd.ttf", "impact.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/impact.ttf"]:
        try:
            font = ImageFont.truetype(candidate, font_size)
            break
        except OSError:
            continue
    if font is None:
        font = ImageFont.load_default()

    total_h = len(lines) * int(font_size * 1.12)
    y = max(60, (size[1] - total_h) // 2)
    x_right = size[0] - 110

    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        tw = bbox[2] - bbox[0]
        draw.text((x_right - tw, y), line, fill=0, font=font)
        y += int(font_size * 1.12)

    img.putalpha(alpha_mask)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, "PNG")
    return output_path


def apply_soft_shadow(shape, blur_pt: float = 9.0, alpha_pct: int = 14) -> None:
    """Attach a subtle outer drop shadow (used on Layered Circle-Tabs Accordion shapes)."""
    ns_a = "http://schemas.openxmlformats.org/drawingml/2006/main"
    sp_pr = shape._element.spPr
    for old in list(sp_pr.findall(f"{{{ns_a}}}effectLst")):
        sp_pr.remove(old)
    blur_emu = int(round(blur_pt * 12700))
    alpha_val = int(round(alpha_pct * 1000))
    eff_xml = (
        f'<a:effectLst xmlns:a="{ns_a}">'
        f'  <a:outerShdw blurRad="{blur_emu}" dist="0" dir="0" sx="104000" sy="104000" algn="ctr" rotWithShape="0">'
        f'    <a:srgbClr val="000000"><a:alpha val="{alpha_val}"/></a:srgbClr>'
        f'  </a:outerShdw>'
        f'</a:effectLst>'
    )
    sp_pr.append(etree.fromstring(eff_xml))


def apply_3d_perspective_tilt(shape, y_deg: float = 290.0, fov_deg: float = 80.0) -> None:
    """Inject OpenXML <a:scene3d> for 3D Perspective Floor Tilt Morph.

    Pass y_deg=0.0, fov_deg=0.0 on Slide 1 and y_deg=290.0, fov_deg=80.0 on Slide 2
    so PowerPoint smoothly interpolates the 3D tilt during Morph.
    """
    ns_a = "http://schemas.openxmlformats.org/drawingml/2006/main"
    sp_pr = shape._element.spPr
    for old in list(sp_pr.findall(f"{{{ns_a}}}scene3d")):
        sp_pr.remove(old)

    lon_val = int(round((y_deg % 360.0) * 60000))
    fov_attr = f' fov="{int(round(fov_deg * 60000))}"' if fov_deg > 0 else ""
    prst = "perspectiveFront" if fov_deg > 0 else "orthographicFront"
    scene_xml = (
        f'<a:scene3d xmlns:a="{ns_a}">'
        f'  <a:camera prst="{prst}"{fov_attr}>'
        f'    <a:rot lat="0" lon="{lon_val}" rev="0"/>'
        f'  </a:camera>'
        f'  <a:lightRig rig="threePt" dir="t"/>'
        f'</a:scene3d>'
    )
    sp_pr.append(etree.fromstring(scene_xml))


def add_accordion_circle(
    slide,
    x: float,
    y: float,
    diameter: float,
    fill_rgb: RGBColor,
    morph_name: str,
    with_shadow: bool = True,
):
    """Create an oversized tonal circle tab for the Layered Circle-Tabs Accordion Morph."""
    oval = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(diameter), Inches(diameter))
    oval.shadow.inherit = False
    oval.fill.solid()
    oval.fill.fore_color.rgb = fill_rgb
    oval.line.fill.background()
    oval.name = morph_name
    if with_shadow:
        apply_soft_shadow(oval)
    return oval

