"""Generate the multi-size Windows icon for Presentation Studio."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT_DIR = Path(__file__).resolve().parent.parent
OUT_ICON = ROOT_DIR / "app" / "static" / "studio_icon.ico"


def build_icon() -> Path:
    size = 512  # Draw at 2x for crisp anti-aliasing
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Dark rounded-square badge (#181715)
    d.rounded_rectangle([24, 24, size - 24, size - 24], radius=104, fill=(24, 23, 21, 255))

    # Crisp white slide frame
    fx0, fy0, fx1, fy1 = 104, 128, 408, 344
    d.rounded_rectangle([fx0, fy0, fx1, fy1], radius=24, outline=(255, 255, 255, 255), width=22)

    # Cobalt top progress bar accent (#213EC7)
    d.rounded_rectangle([144, 168, 304, 190], radius=11, fill=(33, 62, 199, 255))

    # Subtle slide content lines
    d.rounded_rectangle([144, 224, 286, 246], radius=11, fill=(255, 255, 255, 255))
    d.rounded_rectangle([144, 272, 368, 294], radius=11, fill=(207, 203, 194, 255))

    # Stand stem and base
    d.rectangle([245, 344, 267, 398], fill=(255, 255, 255, 255))
    d.rounded_rectangle([184, 386, 328, 408], radius=11, fill=(255, 255, 255, 255))

    OUT_ICON.parent.mkdir(parents=True, exist_ok=True)
    icon_img = img.resize((256, 256), Image.Resampling.LANCZOS)
    icon_img.save(
        OUT_ICON,
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    return OUT_ICON


if __name__ == "__main__":
    p = build_icon()
    print(f"Created icon: {p} ({p.stat().st_size} bytes)")
