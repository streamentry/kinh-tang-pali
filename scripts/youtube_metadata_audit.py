#!/usr/bin/env python3
"""Audit YouTube titles, descriptions, routes, playlists, and artwork without network access."""
import json
from datetime import datetime, timezone
from pathlib import Path

from youtube_batch import cover_status
from youtube_render import EDITIONS, ROOT, WORK, sha256
from youtube_upload import playlist_spec, video_description, video_title
from youtube_auth import write_private

OUTPUT = WORK / "metadata-audit.json"
MAX_TITLE = 100
MAX_DESCRIPTION = 5000
MAX_PLAYLIST_TITLE = 150
CONSERVATIVE_PLAYLIST_ID = "PL" + ("x" * 32)


def artwork_for(track):
    if cover_status(track)[0] == "registered-cover":
        cover = track["cover"]
        return {"kind": "registered-cover", "license": cover["license"],
                "sha256": cover["sha256"], "author": cover["author"],
                "source_page": cover["sourcePage"], "license_url": cover.get("licenseUrl")}
    return {"kind": "project-title-card", "id": "youtube-title-card-v1", "license": "MIT",
            "source": "scripts/youtube_render.py", "source_sha256": sha256(ROOT / "scripts/youtube_render.py"),
            "author": "Kinh Tạng Pāli Việt project"}


def main():
    inventory = json.loads((WORK / "inventory.json").read_text())
    titles_over = []
    descriptions_over = []
    missing_links = []
    empty_titles = []
    playlist_titles_over = []
    title_fallbacks = []
    cover_counts = {"registered-cover": 0, "project-title-card": 0}
    max_title = 0
    max_description = 0

    keys = [track["key"] for track in inventory["tracks"]]
    if len(keys) != len(set(keys)):
        raise SystemExit("Inventory has duplicate track keys.")

    for track in inventory["tracks"]:
        edition = EDITIONS[track["edition"]]
        title = video_title(track, edition)
        spec = playlist_spec(track)
        artwork = artwork_for(track)
        description = video_description(track, edition, artwork, CONSERVATIVE_PLAYLIST_ID)
        max_title = max(max_title, len(title))
        max_description = max(max_description, len(description))
        cover_counts[artwork["kind"]] += 1

        if not title.strip():
            empty_titles.append(track["key"])
        if len(title) > MAX_TITLE:
            titles_over.append({"key": track["key"], "length": len(title), "title": title})
        if len(description) > MAX_DESCRIPTION:
            descriptions_over.append({"key": track["key"], "length": len(description)})
        if len(spec["title"]) > MAX_PLAYLIST_TITLE:
            playlist_titles_over.append({"key": track["key"], "length": len(spec["title"])})
        if track["suttaUrl"] not in description:
            missing_links.append(track["key"])
        if track["language"] == "en" and track.get("titleSource") == "pali-title-fallback":
            title_fallbacks.append(track["key"])

    issues = titles_over + descriptions_over + playlist_titles_over
    issues.extend({"key": key, "issue": "empty-title"} for key in empty_titles)
    issues.extend({"key": key, "issue": "sutta-link-missing"} for key in missing_links)
    audit = {
        "schema": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "inventory_tracks": len(inventory["tracks"]),
        "checks": {
            "title_limit": MAX_TITLE,
            "description_limit": MAX_DESCRIPTION,
            "playlist_title_limit": MAX_PLAYLIST_TITLE,
            "unique_track_keys": len(keys) == len(set(keys)),
            "titles_over_limit": len(titles_over),
            "descriptions_over_limit": len(descriptions_over),
            "playlist_titles_over_limit": len(playlist_titles_over),
            "empty_titles": len(empty_titles),
            "missing_sutta_links": len(missing_links),
        },
        "title_truncation_examples": [
            {"key": track["key"], "title_source": track.get("titleSource"),
             "title": video_title(track, EDITIONS[track["edition"]])}
            for track in inventory["tracks"] if "…" in video_title(track, EDITIONS[track["edition"]])
        ][:20],
        "english_pali_title_fallbacks": title_fallbacks,
        "artwork_plan_counts": cover_counts,
        "maximum_title_length": max_title,
        "maximum_description_length": max_description,
        "issues": issues,
        "human_audio_review": "pending until a person listens",
    }
    write_private(OUTPUT, audit)
    print(json.dumps({"tracks": audit["inventory_tracks"], "issues": len(issues),
                      "title_fallbacks": len(title_fallbacks), "artwork": cover_counts,
                      "max_title": max_title, "max_description": max_description,
                      "output": str(OUTPUT)}, ensure_ascii=False))
    if issues:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
