"""Draw the Christmas Cards app icon and write PNG, ICNS, and ICO files."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ICON_DIR = Path(__file__).resolve().parent / "icons"
SIZES = (16, 32, 48, 64, 128, 256, 512, 1024)


def draw_icon(size: int) -> Image.Image:
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    margin = max(1, size // 16)
    radius = max(2, size // 6)
    draw.rounded_rectangle(
        (margin, margin, size - margin - 1, size - margin - 1),
        radius=radius,
        fill=(30, 61, 50, 255),
    )
    inset = size // 5
    draw.rounded_rectangle(
        (inset, inset + size // 18, size - inset, size - inset),
        radius=max(2, size // 18),
        fill=(243, 239, 228, 255),
    )
    band_top = inset + size // 18
    draw.rectangle(
        (inset, band_top, size - inset, band_top + max(2, size // 10)),
        fill=(140, 42, 42, 255),
    )
    letter = "C"
    font = _font(max(10, size // 3))
    box = draw.textbbox((0, 0), letter, font=font)
    text_w = box[2] - box[0]
    text_h = box[3] - box[1]
    draw.text(
        ((size - text_w) / 2 - box[0], (size - text_h) / 2 + size // 18 - box[1]),
        letter,
        font=font,
        fill=(30, 61, 50, 255),
    )
    return image


def _font(size: int) -> ImageFont.ImageFont:
    for candidate in (
        "/System/Library/Fonts/Supplemental/Georgia.ttf",
        "/System/Library/Fonts/Supplemental/Times New Roman.ttf",
        "C:\\Windows\\Fonts\\georgia.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    ):
        path = Path(candidate)
        if path.is_file():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


def write_pngs() -> Path:
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    master = draw_icon(1024)
    master_path = ICON_DIR / "christmas-cards.png"
    master.save(master_path)
    for size in SIZES:
        draw_icon(size).save(ICON_DIR / f"christmas-cards-{size}.png")
    return master_path


def write_icns() -> None:
    if sys.platform != "darwin":
        return
    iconset = ICON_DIR / "christmas-cards.iconset"
    if iconset.exists():
        shutil.rmtree(iconset)
    iconset.mkdir()
    mapping = {
        "icon_16x16.png": 16,
        "icon_16x16@2x.png": 32,
        "icon_32x32.png": 32,
        "icon_32x32@2x.png": 64,
        "icon_128x128.png": 128,
        "icon_128x128@2x.png": 256,
        "icon_256x256.png": 256,
        "icon_256x256@2x.png": 512,
        "icon_512x512.png": 512,
        "icon_512x512@2x.png": 1024,
    }
    for name, size in mapping.items():
        draw_icon(size).save(iconset / name)
    subprocess.run(
        ["iconutil", "-c", "icns", str(iconset), "-o", str(ICON_DIR / "christmas-cards.icns")],
        check=True,
    )
    shutil.rmtree(iconset)


def write_ico() -> None:
    draw_icon(256).save(
        ICON_DIR / "christmas-cards.ico",
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )


def main() -> int:
    write_pngs()
    write_ico()
    write_icns()
    print(f"Wrote icons to {ICON_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
