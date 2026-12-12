#!/usr/bin/env python3
"""Render, publish, verify, and reclaim one YouTube video at a time."""
import argparse
import fcntl
import json
import subprocess
import sys
import time
from datetime import datetime, time as clock_time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from youtube_auth import write_private
from youtube_render import ROOT, WORK, sha256
from youtube_upload import EDITIONS, playlist_spec, video_title

RIGHTS_PATH = WORK / "youtube-rights.json"
PROGRESS_PATH = WORK / "progress.json"
LOCK_PATH = WORK / "batch.lock"
ALLOWED_COVER_LICENSES = {"CC0-1.0", "PD", "CC-BY-1.0", "CC-BY-2.0", "CC-BY-2.5",
                          "CC-BY-3.0", "CC-BY-4.0"}
EDITOR_DECISION = {
    "id": "youtube-all-registered-audio-2026-12-06",
    "date": "2026-12-06",
    "basis": "Explicit user/editor instruction to publish all currently registered Vietnamese and English audio on YouTube and the later request to publish it as Creative Commons.",
    "youtube_license": "creativeCommon",
    "limit": "The YouTube Creative Commons Attribution setting applies to the video compilation only; source licenses and required credits remain separate.",
}
DAILY_UPLOAD_CAP = 25
PACIFIC = ZoneInfo("America/Los_Angeles")
YOUTUBE_VIDEO_LICENSE = "creativeCommon"


def now():
    return datetime.now(timezone.utc).isoformat()


def read_json(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def cover_status(track):
    cover = track.get("cover") or {}
    license_id = cover.get("license")
    if cover.get("asset") and cover.get("sha256") and cover.get("sourcePage") \
            and license_id in ALLOWED_COVER_LICENSES:
        return "registered-cover", None
    return "project-title-card", f"registered cover not used because its terms are {license_id or 'NOASSERTION'}"


def source_basis(track):
    kinds = track.get("sourceKinds", [])
    if track["language"] == "en":
        third_party = []
        project = []
        if "english-sujato" in kinds:
            third_party.append({
                "layer": "english-sujato",
                "holder": "Bhikkhu Sujato",
                "license": "NOASSERTION",
                "note": "The user's YouTube instruction is recorded as internal editor authorization; the source license remains unasserted.",
            })
        if "english-project" in kinds:
            project.append({"layer": "english-project", "license": "CC0-1.0"})
        return {"source_kinds": kinds, "third_party": third_party, "project": project}
    return {"source_kinds": kinds, "project": [{"layer": "vietnamese-project", "license": "CC0-1.0"}]}


def text_rights_hold_reason(track):
    """Fail closed when narration includes a third-party text with no asserted license."""
    unasserted = [item for item in source_basis(track).get("third_party", [])
                  if not item.get("license") or item.get("license") == "NOASSERTION"]
    if not unasserted:
        return None
    layers = ", ".join(item.get("layer", "unknown source") for item in unasserted)
    return (f"YouTube redistribution is on hold: {layers} has NOASSERTION and no "
            "documented redistribution permission is recorded.")


def rights_record(track, render, channel_id):
    artwork = dict(render["artwork"])
    artwork["treatment"] = "static 16:9 video card with UID, edition, and title overlay"
    return {
        "channel": channel_id,
        "video_sha256": render["video_sha256"],
        "thumbnail_sha256": render["thumbnail_sha256"],
        "audio_basis": {
            "parts": [{"sha256": part["sha256"], "url": part["url"],
                       "bytes": part["bytes"], "duration_seconds": part["duration_seconds"]}
                      for part in track["parts"]],
            "source_kinds": track["sourceKinds"],
            "source_identity": track.get("sourceIdentity", {}),
            "review_status": track.get("reviewStatus", "pending"),
        },
        "text_basis": source_basis(track),
        "image_basis": artwork,
        "editor": EDITOR_DECISION,
        "youtube_license": YOUTUBE_VIDEO_LICENSE,
        "made_for_kids": track["edition"] == "children",
        "synthetic_disclosure": True,
    }


def make_audit(inventory):
    items = []
    for track in inventory["tracks"]:
        image_status, reason = cover_status(track)
        text = source_basis(track)
        text_hold = text_rights_hold_reason(track)
        items.append({
            "key": track["key"], "cover_license": (track.get("cover") or {}).get("license"),
            "image_status": image_status, "fallback_reason": reason,
            "text_source_kinds": track["sourceKinds"],
            "third_party_source_terms": text.get("third_party", []),
            "text_status": "held" if text_hold else "project-or-licensed",
            "text_hold_reason": text_hold,
            "editor_instruction": EDITOR_DECISION["id"],
            "review_status": track.get("reviewStatus", "pending"),
        })
    return {"schema": 1, "generated_at": now(), "tracks": len(items),
            "registered_covers": sum(item["image_status"] == "registered-cover" for item in items),
            "project_title_cards": sum(item["image_status"] == "project-title-card" for item in items),
            "image_holds": sum(item["image_status"] == "hold" for item in items),
            "text_rights_holds": sum(item["text_status"] == "held" for item in items),
            "items": items}


def save_rights(track, render, channel_id, rights):
    rights[track["key"]] = rights_record(track, render, channel_id)
    write_private(RIGHTS_PATH, rights)


def cleanup_source_cache(track):
    for part in track["parts"]:
        cached = WORK / "source-cache" / f"{part['sha256']}.mp3"
        if cached.is_file() and cached.stat().st_size == part["bytes"] and sha256(cached) == part["sha256"]:
            cached.unlink()


def completed_track(track, progress):
    key = track["key"]
    state_path = WORK / "renders" / key / "upload.json"
    state = read_json(state_path, {})
    complete = (state.get("processing") == "succeeded" and state.get("visibility") == "public"
                and state.get("playlist_visibility") == "public" and state.get("playlist_verified")
                and state.get("playlist_title_verified") and state.get("thumbnail_verified")
                and state.get("title_verified") and state.get("description_verified")
                and state.get("local_render_removed") and state.get("video_id"))
    if complete:
        existing = progress.get("tracks", {}).get(key, {})
        if (existing.get("status") in {"public", "already-public"}
                and existing.get("video_id") == state["video_id"]
                and existing.get("video_sha256") == state.get("video_sha256")
                and existing.get("thumbnail_sha256") == state.get("thumbnail_sha256")):
            return True
        progress.setdefault("tracks", {})[key] = {
            "key": key, "status": "public", "video_id": state["video_id"],
            "playlist_id": state.get("playlist_id"), "reconciled_at": now(),
            "reconciled_from": "per-track upload.json final API readback",
            "video_sha256": state.get("video_sha256"),
            "thumbnail_sha256": state.get("thumbnail_sha256"),
        }
        write_private(PROGRESS_PATH, progress)
        return True
    return False


def uploads_in_current_quota_day(progress):
    today = datetime.now(timezone.utc).astimezone(PACIFIC).date()
    count = 0
    for record in progress.get("tracks", {}).values():
        if record.get("status") not in {"public", "already-public"}:
            continue
        timestamp = record.get("completed_at") or record.get("reconciled_at")
        if not timestamp:
            # Missing timestamps are counted conservatively so an old record
            # cannot cause the runner to exceed the daily insert cap.
            count += 1
            continue
        try:
            completed_at = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        except (TypeError, ValueError):
            count += 1
            continue
        if completed_at.astimezone(PACIFIC).date() == today:
            count += 1
    return count, today


def upload_one(track, args, rights):
    folder = WORK / "renders" / track["key"]
    render_path = folder / "render.json"
    state_path = folder / "upload.json"
    state = read_json(state_path, {})
    if state.get("visibility") == "public" and state.get("playlist_visibility") == "public" \
            and state.get("local_render_removed"):
        cleanup_source_cache(track)
        return {"key": track["key"], "status": "already-public", "video_id": state.get("video_id")}

    if not render_path.exists():
        result = subprocess.run([sys.executable, str(ROOT / "scripts/youtube_render.py"), track["key"]],
                                cwd=ROOT, text=True, capture_output=True)
        if result.returncode != 0:
            raise RuntimeError(f"Render stopped for {track['key']}: {result.stderr.strip() or result.stdout.strip()}")
    render = read_json(render_path, None)
    if not render or render.get("track", {}).get("key") != track["key"]:
        raise RuntimeError(f"Render evidence is missing or mismatched for {track['key']}.")
    if render.get("track") != track:
        raise RuntimeError(f"Render source/metadata changed since preflight for {track['key']}; preserve it and refresh the inventory.")
    state = read_json(state_path, {})
    if not state.get("video_id") and not (folder / "video.mp4").is_file():
        raise RuntimeError(f"No local video exists for a track without a saved YouTube ID: {track['key']}.")
    save_rights(track, render, args.channel, rights)

    deadline = time.monotonic() + args.max_processing_minutes * 60
    while True:
        result = subprocess.run([
            sys.executable, str(ROOT / "scripts/youtube_upload.py"), track["key"],
            "--client", str(args.client), "--channel", args.channel,
            "--rights", str(RIGHTS_PATH), "--publish",
        ], cwd=ROOT, text=True, capture_output=True)
        state = read_json(state_path, {})
        if result.returncode == 0:
            report = json.loads(result.stdout)
            if (report.get("visibility") != "public" or not report.get("playlist_verified")
                    or not report.get("thumbnail_verified") or not report.get("local_render_removed")):
                raise RuntimeError(f"Final upload report is incomplete for {track['key']}.")
            if (folder / "video.mp4").exists() or (folder / "thumbnail.jpg").exists():
                raise RuntimeError(f"Local video or thumbnail remains after successful upload: {track['key']}.")
            cleanup_source_cache(track)
            return {"key": track["key"], "status": "public", "video_id": report["video_id"],
                    "playlist_id": report["playlist_id"], "completed_at": now(),
                    "video_sha256": render["video_sha256"], "thumbnail_sha256": render["thumbnail_sha256"]}

        if state.get("video_id") and state.get("processing") == "processing":
            if time.monotonic() >= deadline:
                raise RuntimeError(f"YouTube is still processing {track['key']}; saved video ID {state['video_id']} and preserved local render.")
            time.sleep(args.poll_seconds)
            continue
        detail = result.stderr.strip() or result.stdout.strip() or f"exit {result.returncode}"
        raise RuntimeError(f"Upload stopped for {track['key']}: {detail}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", type=Path)
    parser.add_argument("--channel")
    parser.add_argument("--keys", nargs="+", help="Exact inventory keys; otherwise select eligible pending tracks in catalog order.")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--poll-seconds", type=int, default=30)
    parser.add_argument("--max-processing-minutes", type=int, default=90)
    parser.add_argument("--audit-only", action="store_true", help="Write a local rights/hold inventory without rendering or uploading.")
    parser.add_argument("--plan-only", action="store_true", help="Plan the next sequential batch without publishing.")
    parser.add_argument("--publish", action="store_true", help="Required acknowledgement that eligible videos will be public.")
    args = parser.parse_args()
    if args.limit < 1 or args.limit > DAILY_UPLOAD_CAP:
        raise SystemExit(f"Daily batch limit must be from 1 to {DAILY_UPLOAD_CAP} until actual quotas are measured.")
    if args.poll_seconds < 10 or args.max_processing_minutes < 1:
        raise SystemExit("Processing poll settings are invalid.")
    inventory = read_json(WORK / "inventory.json", None)
    if not inventory or inventory.get("schema") != 1:
        raise SystemExit("Regenerate the registered-track inventory before using the batch runner.")
    if args.audit_only:
        audit = make_audit(inventory)
        write_private(WORK / "rights-audit.json", audit)
        print(json.dumps({k: audit[k] for k in (
            "tracks", "registered_covers", "project_title_cards", "image_holds", "text_rights_holds"
        )}))
        return
    progress = read_json(PROGRESS_PATH, {"schema": 1, "channel": args.channel, "tracks": {}})
    channel_id = args.channel or progress.get("channel")
    if not channel_id:
        token_path = WORK / "oauth-token.json"
        channel_id = read_json(token_path, {}).get("channel_id") if token_path.exists() else None
    if not channel_id:
        raise SystemExit("A channel ID is needed to plan the next batch.")
    if progress.get("channel") and progress.get("channel") != channel_id:
        raise SystemExit("Progress ledger belongs to a different channel.")
    progress["channel"] = channel_id
    for track in inventory["tracks"]:
        completed_track(track, progress)
    used_today, quota_date = uploads_in_current_quota_day(progress)
    remaining_today = max(0, DAILY_UPLOAD_CAP - used_today)
    rows = {track["key"]: track for track in inventory["tracks"]}
    held_pending = [track for track in inventory["tracks"]
                    if not completed_track(track, progress) and text_rights_hold_reason(track)]
    requested = args.keys
    if not requested:
        requested = [track["key"] for track in inventory["tracks"]
                     if not completed_track(track, progress) and not text_rights_hold_reason(track)][:args.limit]
        if not requested:
            if held_pending:
                print(json.dumps({"status": "all-remaining-tracks-held-for-text-rights",
                                  "held_tracks": len(held_pending)}, ensure_ascii=False))
                return
            print(json.dumps({"status": "all-inventory-tracks-reconciled", "tracks": len(inventory["tracks"])}))
            return
    missing = [key for key in requested if key not in rows]
    if missing:
        raise SystemExit(f"Keys are not in the current inventory: {', '.join(missing)}")
    if len(set(requested)) != len(requested):
        raise SystemExit("Duplicate keys are not allowed in one batch.")
    if len(requested) > args.limit:
        raise SystemExit("Explicit key count exceeds the daily batch limit.")
    pending_requested = [key for key in requested if not completed_track(rows[key], progress)]
    if args.plan_only:
        current_quota_date = quota_date
        quota_date = current_quota_date if remaining_today else current_quota_date + timedelta(days=1)
        reset_date = current_quota_date + timedelta(days=1) if remaining_today else quota_date
        reset_at = datetime.combine(reset_date, clock_time.min, PACIFIC).astimezone(timezone.utc)
        plan = {
            "schema": 1, "generated_at": now(), "channel_id": channel_id,
            "inventory_tracks": len(inventory["tracks"]),
            "completed_tracks": sum(completed_track(t, progress) for t in inventory["tracks"]),
            "uploads_logged_in_current_quota_day": used_today,
            "daily_upload_cap": DAILY_UPLOAD_CAP,
            "quota_date_pacific": quota_date.isoformat(),
            "next_reset_utc": reset_at.isoformat(),
            "text_rights_hold_count": len(held_pending),
            "text_rights_hold_sample": [track["key"] for track in held_pending[:20]],
            "tracks": [],
        }
        for key in pending_requested:
            track = rows[key]
            plan["tracks"].append({
                "key": key, "title": video_title(track, EDITIONS[track["edition"]]),
                "uid": track["uid"], "collection": track["collection"],
                "edition": track["edition"], "language": track["language"],
                "sutta_url": track["suttaUrl"],
                "playlist_title": playlist_spec(track)["title"],
                "duration_minutes": round(sum(p["duration_seconds"] for p in track["parts"]) / 60, 2),
                "registered_parts": len(track["parts"]),
                "registered_bytes": sum(p["bytes"] for p in track["parts"]),
                "artwork_plan": cover_status(track)[0],
                "youtube_license": YOUTUBE_VIDEO_LICENSE,
                "source_kinds": track["sourceKinds"],
                "text_rights_note": source_basis(track),
                "review_status": track.get("reviewStatus", "pending"),
            })
        write_private(WORK / "next-batch-plan.json", plan)
        print(json.dumps({"status": "planned-only", "tracks": len(plan["tracks"]),
                          "quota_date_pacific": plan["quota_date_pacific"],
                          "next_reset_utc": plan["next_reset_utc"],
                          "text_rights_hold_count": plan["text_rights_hold_count"],
                          "output": str(WORK / "next-batch-plan.json")}, ensure_ascii=False))
        return

    blocked = [(key, text_rights_hold_reason(rows[key])) for key in pending_requested
               if text_rights_hold_reason(rows[key])]
    if blocked:
        key, reason = blocked[0]
        raise SystemExit(f"Held {key}: {reason}")
    if not args.client or not channel_id:
        raise SystemExit("Publishing requires the OAuth desktop client JSON and channel ID.")
    if not args.publish:
        raise SystemExit("Pass --publish to explicitly authorize public visibility for this batch.")
    if not args.client.is_file():
        raise SystemExit("OAuth desktop client JSON was not found.")
    if remaining_today == 0:
        raise SystemExit(f"Internal daily upload cap ({DAILY_UPLOAD_CAP}) reached for {quota_date} Pacific Time.")
    if len(pending_requested) > remaining_today:
        raise SystemExit(f"Only {remaining_today} video slots remain for {quota_date} Pacific Time.")
    print(json.dumps({"quota_date_pacific": quota_date.isoformat(),
                      "uploads_logged_today": used_today,
                      "daily_cap": DAILY_UPLOAD_CAP,
                      "selected_new_tracks": len(pending_requested)}, ensure_ascii=False), flush=True)

    rights = read_json(RIGHTS_PATH, {})
    with LOCK_PATH.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("Another YouTube batch owns the singleton lock.")
        for key in requested:
            track = rows[key]
            if completed_track(track, progress):
                result = upload_one(track, args, rights)
                progress["tracks"][key] = result
                write_private(PROGRESS_PATH, progress)
                print(json.dumps(result, ensure_ascii=False), flush=True)
                continue
            used_today, quota_date = uploads_in_current_quota_day(progress)
            if used_today >= DAILY_UPLOAD_CAP:
                raise SystemExit(f"Internal daily upload cap ({DAILY_UPLOAD_CAP}) reached for {quota_date} Pacific Time; remaining tracks stay queued.")
            status, reason = cover_status(track)
            if status == "hold":
                progress["tracks"][key] = {"status": "held", "reason": reason, "updated_at": now()}
                write_private(PROGRESS_PATH, progress)
                raise SystemExit(f"Held {key}: {reason}")
            result = upload_one(track, args, rights)
            progress["tracks"][key] = result
            write_private(PROGRESS_PATH, progress)
            print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
