"""Resize the holly envelope artwork into PNG, ICNS, and ICO app icons."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ICON_DIR = Path(__file__).resolve().parent / "icons"
STATIC_DIR = ROOT / "christmas_cards" / "static"
SOURCE = ICON_DIR / "holly-envelope.png"
SIZES = (16, 32, 48, 64, 128, 256, 512, 1024)
WEB_ICON_SIZE = 256


def load_source() -> Image.Image:
    if not SOURCE.is_file():
        raise SystemExit(f"Missing source icon: {SOURCE}")
    return Image.open(SOURCE).convert("RGBA")


def resize_icon(source: Image.Image, size: int) -> Image.Image:
    return source.resize((size, size), Image.Resampling.LANCZOS)


def write_pngs(source: Image.Image) -> Path:
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    master = resize_icon(source, 1024)
    master_path = ICON_DIR / "christmas-cards.png"
    master.save(master_path)
    for size in SIZES:
        resize_icon(source, size).save(ICON_DIR / f"christmas-cards-{size}.png")
    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    resize_icon(source, WEB_ICON_SIZE).save(STATIC_DIR / "icon.png")
    return master_path


def write_icns(source: Image.Image) -> None:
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
        resize_icon(source, size).save(iconset / name)
    subprocess.run(
        ["iconutil", "-c", "icns", str(iconset), "-o", str(ICON_DIR / "christmas-cards.icns")],
        check=True,
    )
    shutil.rmtree(iconset)


def write_ico(source: Image.Image) -> None:
    resize_icon(source, 256).save(
        ICON_DIR / "christmas-cards.ico",
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )


def main() -> int:
    source = load_source()
    write_pngs(source)
    write_ico(source)
    write_icns(source)
    print(f"Wrote icons to {ICON_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
