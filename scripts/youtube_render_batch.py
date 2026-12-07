#!/usr/bin/env python3
"""Sequentially pre-render the planned YouTube batch without uploading or deleting media."""
import fcntl
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from youtube_auth import write_private
from youtube_render import EDITIONS, ROOT, WORK, sha256
from youtube_upload import video_title

LOCK_PATH = WORK / "batch.lock"
PLAN_PATH = WORK / "next-batch-plan.json"
PREFLIGHT_PATH = WORK / "render-preflight.json"


def read_json(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def check_render(track, folder):
    render_path = folder / "render.json"
    evidence = read_json(render_path)
    if not evidence or evidence.get("track") != track:
        raise SystemExit(f"Render evidence is missing or stale for {track['key']}.")
    video = folder / "video.mp4"
    thumbnail = folder / "thumbnail.jpg"
    if not video.is_file() or sha256(video) != evidence.get("video_sha256"):
        raise SystemExit(f"Local MP4 is missing or its hash differs for {track['key']}.")
    if not thumbnail.is_file() or sha256(thumbnail) != evidence.get("thumbnail_sha256"):
        raise SystemExit(f"Local thumbnail is missing or its hash differs for {track['key']}.")
    return evidence


def main():
    plan = read_json(PLAN_PATH)
    if not plan or plan.get("schema") != 1 or not plan.get("tracks"):
        raise SystemExit("No prepared next-batch plan exists.")
    inventory = read_json(WORK / "inventory.json")
    current = {track["key"]: track for track in inventory["tracks"]}
    preflight = {
        "schema": 1,
        "batch_quota_date_pacific": plan["quota_date_pacific"],
        "started_at": datetime.now(timezone.utc).isoformat(),
        "tracks": {},
    }
    with LOCK_PATH.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("Another YouTube batch owns the singleton lock.")
        for item in plan["tracks"]:
            key = item["key"]
            track = current.get(key)
            if not track:
                raise SystemExit(f"Planned track is absent from the current inventory: {key}")
            current_duration = round(sum(part["duration_seconds"] for part in track["parts"]) / 60, 2)
            current_bytes = sum(part["bytes"] for part in track["parts"])
            if (item.get("title") != video_title(track, EDITIONS[track["edition"]])
                    or item.get("sutta_url") != track["suttaUrl"]
                    or item.get("registered_parts") != len(track["parts"])
                    or item.get("registered_bytes") != current_bytes
                    or item.get("duration_minutes") != current_duration):
                raise SystemExit(f"Prepared plan is stale for {key}; regenerate it before rendering.")
            folder = WORK / "renders" / key
            upload = read_json(folder / "upload.json", {})
            if (upload.get("processing") == "succeeded" and upload.get("visibility") == "public"
                    and upload.get("playlist_visibility") == "public" and upload.get("local_render_removed")):
                preflight["tracks"][key] = {"status": "already-public", "video_id": upload.get("video_id")}
            elif (folder / "render.json").exists():
                evidence = check_render(track, folder)
                preflight["tracks"][key] = {
                    "status": "render-ready", "video_sha256": evidence["video_sha256"],
                    "thumbnail_sha256": evidence["thumbnail_sha256"], "bytes": evidence["bytes"],
                    "artwork_kind": evidence.get("artwork", {}).get("kind"),
                }
            else:
                if folder.exists():
                    raise SystemExit(f"Partial render folder exists without a manifest: {key}")
                result = subprocess.run([sys.executable, str(ROOT / "scripts/youtube_render.py"), key],
                                        cwd=ROOT, text=True, capture_output=True)
                if result.returncode != 0:
                    preflight["tracks"][key] = {"status": "render-failed", "error": result.stderr.strip() or result.stdout.strip()}
                    preflight["updated_at"] = datetime.now(timezone.utc).isoformat()
                    write_private(PREFLIGHT_PATH, preflight)
                    raise SystemExit(f"Render failed for {key}; prior outputs remain intact.")
                evidence = check_render(track, folder)
                preflight["tracks"][key] = {
                    "status": "render-ready", "video_sha256": evidence["video_sha256"],
                    "thumbnail_sha256": evidence["thumbnail_sha256"], "bytes": evidence["bytes"],
                    "duration_seconds": evidence["duration_seconds"],
                    "artwork_kind": evidence.get("artwork", {}).get("kind"),
                }
            preflight["updated_at"] = datetime.now(timezone.utc).isoformat()
            write_private(PREFLIGHT_PATH, preflight)
            print(json.dumps({"key": key, **preflight["tracks"][key]}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
