"""Generate the KnowledgeDrop application icon (source + Windows .ico).

Run with: uv run --with pillow python scripts/generate_icon.py
The generated files are committed under resources/icons/.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "resources" / "icons"
OUT.mkdir(parents=True, exist_ok=True)


def draw_icon(size: int) -> Image.Image:
    scale = 4
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = int(s * 0.04)
    radius = int(s * 0.20)

    # Dark navy rounded square backdrop
    d.rounded_rectangle((pad, pad, s - pad, s - pad), radius=radius, fill=(31, 45, 58, 255))
    # Subtle inner border
    d.rounded_rectangle(
        (pad + int(s * 0.03), pad + int(s * 0.03), s - pad - int(s * 0.03), s - pad - int(s * 0.03)),
        radius=int(radius * 0.85),
        outline=(76, 110, 142, 255),
        width=max(1, int(s * 0.012)),
    )

    # Light-blue "drop" / bookmark accent at top-right
    cx, cy = int(s * 0.72), int(s * 0.28)
    r = int(s * 0.075)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(79, 172, 235, 255))

    # Stylised "K" built from thick rounded strokes
    x0, y0 = int(s * 0.28), int(s * 0.25)
    x1, y1 = int(s * 0.28), int(s * 0.75)
    w = max(2, int(s * 0.085))
    d.line((x0, y0, x1, y1), fill=(245, 249, 252, 255), width=w, joint="curve")
    # Upper diagonal of K
    d.line((int(s * 0.66), int(s * 0.25), int(s * 0.31), int(s * 0.52)),
           fill=(245, 249, 252, 255), width=w, joint="curve")
    # Lower diagonal of K
    d.line((int(s * 0.35), int(s * 0.49), int(s * 0.68), int(s * 0.75)),
           fill=(245, 249, 252, 255), width=w, joint="curve")
    # Rounded caps at stroke ends
    cap = w // 2
    for px, py in [(x0, y0), (x1, y1), (int(s * 0.66), int(s * 0.25)), (int(s * 0.68), int(s * 0.75))]:
        d.ellipse((px - cap, py - cap, px + cap, py + cap), fill=(245, 249, 252, 255))

    return img.resize((size, size), Image.Resampling.LANCZOS)


def main() -> None:
    sizes = [16, 24, 32, 48, 64, 128, 256]
    images = [draw_icon(size) for size in sizes]
    ico_path = OUT / "knowledgedrop.ico"
    images[-1].save(
        ico_path,
        format="ICO",
        sizes=[(s, s) for s in sizes],
    )
    png_path = OUT / "knowledgedrop.png"
    draw_icon(256).save(png_path, format="PNG")
    print(f"Wrote {ico_path} and {png_path}")


if __name__ == "__main__":
    main()
