#!/usr/bin/env python3
"""Render one verified sutta edition into a local YouTube preview."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.parse import urlsplit

from PIL import Image, ImageDraw, ImageFont, ImageOps
import requests

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "audio/youtube"
USB = ROOT / "audio/usb-export"
EXPORTS = ("All-Books-Audio-USB-2026-11-26-ORDERED", "All-English-Audio-USB-2026-12-06-ORDERED")
SOURCE_CACHE = WORK / "source-cache"
R2_HOST = "pub-8fa53f5182904685bd0c13d6c894a0e9.r2.dev"
EDITIONS = {
    "original": "Kinh văn Việt 2026", "children": "Diễn giải cho trẻ em",
    "adults": "Diễn giải cho người trưởng thành", "older-adults": "Diễn giải cho người lớn tuổi",
    "english-standard": "English Audio",
}
ALLOWED_COVER_LICENSES = {"CC0-1.0", "PD", "CC-BY-1.0", "CC-BY-2.0", "CC-BY-2.5",
                          "CC-BY-3.0", "CC-BY-4.0"}


def sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def local_parts(parts):
    candidates = {}
    for name in EXPORTS:
        folder = USB / name
        with (folder / "manifest.csv").open(newline="", encoding="utf-8") as source:
            for row in csv.DictReader(source):
                digest = row.get("sha256") or row["expected_sha256"]
                path = (folder / (row.get("ordered_path") or row["relative_path"])).resolve()
                if path.is_relative_to(folder.resolve()):
                    candidates.setdefault(digest, []).append(path)
    for part in parts:
        for path in candidates.get(part["sha256"], []):
            if path.is_file() and path.stat().st_size == part["bytes"] and sha256(path) == part["sha256"]:
                yield path
                break
        else:
            url = urlsplit(part["url"])
            if url.scheme != "https" or url.hostname != R2_HOST:
                raise SystemExit(f"Registered MP3 URL is outside the approved R2 host: {url.hostname}")
            SOURCE_CACHE.mkdir(parents=True, exist_ok=True)
            cached = SOURCE_CACHE / f"{part['sha256']}.mp3"
            if cached.is_file() and cached.stat().st_size == part["bytes"] and sha256(cached) == part["sha256"]:
                yield cached
                continue
            cached.unlink(missing_ok=True)
            temp = SOURCE_CACHE / f".{part['sha256']}.download.tmp"
            digest = hashlib.sha256()
            byte_count = 0
            try:
                with requests.get(part["url"], stream=True, timeout=(20, 120), allow_redirects=False) as response:
                    if response.status_code != 200:
                        raise SystemExit(f"Registered MP3 fetch failed (HTTP {response.status_code}).")
                    with temp.open("wb") as output:
                        for block in response.iter_content(1024 * 1024):
                            if block:
                                output.write(block)
                                digest.update(block)
                                byte_count += len(block)
                        output.flush()
                        os.fsync(output.fileno())
                if byte_count != part["bytes"] or digest.hexdigest() != part["sha256"]:
                    raise SystemExit(f"Fetched MP3 failed registered size/SHA-256 for {part['sha256']}.")
                os.replace(temp, cached)
            finally:
                temp.unlink(missing_ok=True)
            yield cached


def make_card(track, cover_path, font_path, output):
    canvas = Image.new("RGB", (1920, 1080), "#151c19")
    if cover_path:
        with Image.open(cover_path) as cover:
            cover = ImageOps.contain(cover.convert("RGB"), (1920, 790), Image.Resampling.LANCZOS)
            canvas.paste(cover, ((1920 - cover.width) // 2, (790 - cover.height) // 2))
    else:
        # Project-owned title-card artwork is the rights-safe fallback for covers
        # whose terms cannot be honored by the YouTube video license.
        draw = ImageDraw.Draw(canvas)
        gold = "#d7bd7a"
        line = "#42544d"
        draw.ellipse((1290, 150, 1690, 550), outline=line, width=3)
        draw.ellipse((1350, 210, 1630, 490), outline=gold, width=2)
        draw.arc((1402, 262, 1578, 438), start=205, end=335, fill=line, width=3)
        draw.line((130, 635, 1790, 635), fill=line, width=2)
        draw.line((130, 672, 1790, 672), fill="#2b3a34", width=1)
        draw.text((135, 230), "KINH TẠNG PĀLI", font=ImageFont.truetype(font_path, 44), fill=gold)
        subtitle = "Bản nghe" if track["language"] == "vi" else "Listening edition"
        draw.text((135, 300), subtitle, font=ImageFont.truetype(font_path, 30), fill="#b7c1ba")
        # A quiet open-book outline, with no depiction of a historical scene.
        draw.line((520, 470, 930, 545, 930, 650), fill=gold, width=5)
        draw.line((930, 545, 1340, 470, 1340, 650), fill=gold, width=5)
        draw.line((520, 470, 520, 620, 930, 700, 930, 650), fill=line, width=4)
        draw.line((930, 650, 930, 700, 1340, 620, 1340, 470), fill=line, width=4)
        for y in (530, 565, 600):
            draw.line((585, y, 865, y + 50), fill=line, width=2)
            draw.line((995, y + 50, 1275, y), fill=line, width=2)
    draw = ImageDraw.Draw(canvas)
    draw.text((85, 830), f"{track['uid'].upper()}   ·   {EDITIONS[track['edition']]}",
              font=ImageFont.truetype(font_path, 38), fill="#e9c585")
    for size in range(65, 28, -2):
        font = ImageFont.truetype(font_path, size)
        lines = [""]
        for word in track["title"].split():
            line = f"{lines[-1]} {word}".strip()
            if lines[-1] and draw.textlength(line, font=font) > 1750:
                lines.append(word)
            else:
                lines[-1] = line
        if len(lines) <= 2 and all(draw.textlength(line, font=font) <= 1750 for line in lines):
            draw.multiline_text((85, 895), "\n".join(lines), font=font, fill="#fbf5e7", spacing=6)
            break
    else:
        raise SystemExit("Title cannot fit the video card.")
    canvas.save(output, quality=90)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("track", help="Inventory key, for example sn/sn1.5/original")
    parser.add_argument("--font", default="/System/Library/Fonts/Supplemental/Arial Unicode.ttf")
    args = parser.parse_args()
    inventory = json.loads((WORK / "inventory.json").read_text())
    matches = [track for track in inventory["tracks"] if track["key"] == args.track]
    if len(matches) != 1:
        raise SystemExit("Expected exactly one reader-verified track.")
    track = matches[0]
    cover = track.get("cover")
    if cover and cover.get("license") in ALLOWED_COVER_LICENSES:
        cover_path = (ROOT / cover["asset"]).resolve()
        if not cover_path.is_relative_to(ROOT / "src/assets") or sha256(cover_path) != cover["sha256"]:
            raise SystemExit("Cover file does not match its registration.")
        artwork = {"kind": "registered-cover", "license": cover["license"],
                   "sha256": cover["sha256"], "asset": cover["asset"],
                   "author": cover["author"], "source_page": cover["sourcePage"],
                   "license_url": cover.get("licenseUrl")}
    else:
        cover_path = None
        artwork = {"kind": "project-title-card", "id": "youtube-title-card-v1",
                   "license": "MIT", "source": "scripts/youtube_render.py",
                   "source_sha256": sha256(Path(__file__).resolve()),
                   "author": "Kinh Tạng Pāli Việt project"}
    parts = list(local_parts(track["parts"]))
    duration = sum(part["duration_seconds"] for part in track["parts"])
    output = WORK / "renders" / args.track
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise SystemExit("A render already exists for this edition.")
    if shutil.disk_usage(output.parent).free < max(1_000_000_000, duration * 500_000):
        raise SystemExit("Insufficient scratch space.")
    with tempfile.TemporaryDirectory(prefix=".render-", dir=output.parent) as scratch:
        staging = Path(scratch)
        thumbnail = staging / "thumbnail.jpg"
        make_card(track, cover_path, args.font, thumbnail)
        command = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
                   "-loop", "1", "-framerate", "24", "-i", str(thumbnail)]
        for path in parts:
            command.extend(["-i", str(path)])
        command.extend(["-map", "0:v"])
        if len(parts) == 1:
            command.extend(["-map", "1:a"])
        else:
            streams = "".join(f"[{index}:a]" for index in range(1, len(parts) + 1))
            command.extend(["-filter_complex", f"{streams}concat=n={len(parts)}:v=0:a=1[a]", "-map", "[a]"])
        video = staging / "video.mp4"
        command.extend(["-c:v", "libx264", "-preset", "ultrafast", "-tune", "stillimage",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-ac", "1", "-ar", "48000",
                        "-b:a", "128k", "-movflags", "+faststart", "-shortest", str(video)])
        subprocess.run(command, check=True)
        probe = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams",
                                                     "-show_format", "-of", "json", str(video)]))
        actual = float(probe["format"]["duration"])
        streams = probe["streams"]
        if ([s["codec_name"] for s in streams] != ["h264", "aac"]
                or (streams[0]["width"], streams[0]["height"]) != (1920, 1080)
                or abs(float(streams[1]["duration"]) - duration) > max(0.5, len(parts) * 0.1)
                or actual - float(streams[1]["duration"]) > 1):
            raise SystemExit(f"Rendered media did not pass the stream and duration check ({actual:.2f}s).")
        evidence = {"track": track, "artwork": artwork,
                    "video_sha256": sha256(video), "thumbnail_sha256": sha256(thumbnail),
                    "duration_seconds": actual, "bytes": video.stat().st_size}
        (staging / "render.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n")
        staging.rename(output)
    print(json.dumps({"track": args.track, "output": str(output), "duration_seconds": actual,
                      "bytes": evidence["bytes"]}))


if __name__ == "__main__":
    main()
