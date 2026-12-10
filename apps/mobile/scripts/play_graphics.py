#!/usr/bin/env python3
"""Make the Google Play icon (512x512) and feature graphic (1024x500) from the app's own brand assets.

    python3 scripts/play_graphics.py build/store-media/play

Colours come from source/design-tokens.json and the generated Buddha silhouette from assets/icon.png
(locked to source/brand-mark-buddha.png and source/brand-mark.json), so store art matches the website.
Text uses Charter, a system
serif with full Vietnamese and Pāli coverage, because the site's Noto Serif ships only as woff2 subsets.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

APP = Path(__file__).resolve().parent.parent
TOKENS = json.loads((APP.parent.parent / "source/design-tokens.json").read_text())
SERIF = "/System/Library/Fonts/Supplemental/Charter.ttc"


def colour(name: str) -> tuple[int, int, int]:
    return tuple(round(v * 255) for v in TOKENS[name]["$value"]["components"])  # type: ignore[return-value]


def icon(out: Path) -> Path:
    path = out / "icon-512.png"
    Image.open(APP / "assets/icon.png").convert("RGB").resize((512, 512), Image.LANCZOS).save(path)
    return path


def feature(out: Path) -> Path:
    width, height = 1024, 500
    img = Image.new("RGB", (width, height), colour("paper"))
    draw = ImageDraw.Draw(img)
    mark = Image.open(APP / "assets/icon.png").convert("RGB").resize((220, 220), Image.LANCZOS)
    img.paste(mark, (96, (height - 220) // 2))
    left = 380
    title = ImageFont.truetype(SERIF, 70)
    body = ImageFont.truetype(SERIF, 30)
    draw.text((left, 150), "Kinh Tạng Pāli", font=title, fill=colour("ink"))
    draw.line((left, 250, width - 96, 250), fill=colour("line"), width=2)
    draw.text((left, 276), "Đọc và nghe Kinh Phật Nikāya", font=body, fill=colour("ink"))
    draw.text((left, 320), "Pāli · English · Tiếng Việt", font=body, fill=colour("muted"))
    path = out / "feature-1024x500.png"
    img.save(path)
    return path


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        raise SystemExit(__doc__)
    out = Path(argv[0])
    out.mkdir(parents=True, exist_ok=True)
    for path in (icon(out), feature(out)):
        print(path, Image.open(path).size)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
