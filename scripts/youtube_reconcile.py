#!/usr/bin/env python3
"""Reconcile public YouTube videos, playlist order, links, and local cleanup evidence."""
import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

from youtube_auth import API, channel, client_config, token_request, write_private
from youtube_render import WORK
from youtube_upload import api_json, list_playlist_items, playlist_spec, video_description, video_title

RECONCILIATION_PATH = WORK / "reconciliation.json"


def read_json(path):
    return json.loads(path.read_text())


def artwork_for(evidence, track):
    artwork = evidence.get("artwork")
    if artwork:
        return artwork
    cover = track.get("cover") or {}
    return {"kind": "registered-cover", "license": cover.get("license"),
            "sha256": cover.get("sha256"), "asset": cover.get("asset"),
            "author": cover.get("author"), "source_page": cover.get("sourcePage"),
            "license_url": cover.get("licenseUrl")}


def pages(items, size=50):
    for start in range(0, len(items), size):
        yield items[start:start + size]


def check_video_item(item, expected):
    if not item:
        return {
            "key": expected["key"], "video_id": expected["video_id"],
            "channel_ok": False, "title_ok": False, "description_ok": False,
            "processing": None, "video_visibility": None, "youtube_license": None,
            "license_ok": False, "made_for_kids": None, "thumbnail_present": False,
            "synthetic_disclosure_submitted": expected["synthetic_disclosure_submitted"],
        }, ["video_missing"]

    status = item.get("status", {})
    processing = item.get("processingDetails", {}).get("processingStatus")
    snippet = item.get("snippet", {})
    check = {
        "key": expected["key"], "video_id": expected["video_id"],
        "channel_ok": snippet.get("channelId") == expected["channel_id"],
        "title_ok": snippet.get("title") == expected["title"],
        "description_ok": snippet.get("description") == expected["description"],
        "processing": processing,
        "video_visibility": status.get("privacyStatus"),
        "youtube_license": status.get("license"),
        "license_ok": status.get("license") == expected["youtube_license"],
        "made_for_kids": status.get("selfDeclaredMadeForKids"),
        "thumbnail_present": bool(snippet.get("thumbnails")),
        "synthetic_disclosure_submitted": expected["synthetic_disclosure_submitted"],
    }
    mismatches = []
    for field, label in (("channel_ok", "channel"), ("title_ok", "title"),
                         ("description_ok", "description"), ("license_ok", "license"),
                         ("thumbnail_present", "thumbnail")):
        if not check[field]:
            mismatches.append(label)
    if processing != "succeeded":
        mismatches.append("processing")
    if status.get("privacyStatus") != "public":
        mismatches.append("visibility")
    if status.get("selfDeclaredMadeForKids") is not expected["made_for_kids"]:
        mismatches.append("made_for_kids")
    return check, mismatches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", required=True, type=Path)
    parser.add_argument("--channel", required=True)
    parser.add_argument("--check-pages", action="store_true", help="Also GET each distinct sutta page and verify its route marker.")
    args = parser.parse_args()

    token_file = WORK / "oauth-token.json"
    saved = read_json(token_file)
    client = client_config(args.client)
    if client["client_id"] != saved["client_id"] or saved["channel_id"] != args.channel:
        raise SystemExit("OAuth token does not match the requested channel or client.")
    access = token_request(client, {"grant_type": "refresh_token", "refresh_token": saved["refresh_token"]})["access_token"]
    identity = channel(access)
    if identity["id"] != args.channel:
        raise SystemExit("Live OAuth channel differs from the configured publication channel.")

    inventory = read_json(WORK / "inventory.json")
    progress = read_json(WORK / "progress.json")
    playlist_catalog = read_json(WORK / "playlists.json")
    rights = read_json(WORK / "youtube-rights.json")
    if progress.get("channel") != args.channel or playlist_catalog.get("channel_id") != args.channel:
        raise SystemExit("Local publication ledgers belong to a different channel.")

    tracks = {row["key"]: row for row in inventory["tracks"]}
    public_records = [(key, row) for key, row in progress.get("tracks", {}).items()
                      if row.get("status") in {"public", "already-public"}]
    if len(public_records) > 10000:
        raise SystemExit("Unexpectedly large local publication set.")

    local = {}
    expected_videos = {}
    groups = {}
    errors = []
    for key, record in public_records:
        track = tracks.get(key)
        folder = WORK / "renders" / key
        state_path = folder / "upload.json"
        render_path = folder / "render.json"
        if not track or not state_path.exists() or not render_path.exists():
            errors.append(f"{key}: missing inventory or local upload/render evidence")
            continue
        state = read_json(state_path)
        render = read_json(render_path)
        if state.get("channel") != args.channel or state.get("video_id") != record.get("video_id"):
            errors.append(f"{key}: local progress and upload ledger disagree")
            continue
        if (not state.get("local_render_removed") or (folder / "video.mp4").exists()
                or (folder / "thumbnail.jpg").exists()):
            errors.append(f"{key}: temporary video or thumbnail remains")
        if state.get("processing") != "succeeded" or state.get("visibility") != "public":
            errors.append(f"{key}: local state is not processed and public")
        pid = state.get("playlist_id")
        item_id = state.get("playlist_item_id")
        if not pid or not item_id:
            errors.append(f"{key}: missing playlist identity")
            continue
        art = artwork_for(render, track)
        rights_record = rights.get(key, {})
        expected_title = video_title(track, __import__("youtube_render").EDITIONS[track["edition"]])
        expected_description = video_description(track, __import__("youtube_render").EDITIONS[track["edition"]], art, pid)
        expected_videos[state["video_id"]] = {
            "key": key, "video_id": state["video_id"],
            "title": expected_title, "description": expected_description,
            "playlist_id": pid, "playlist_item_id": item_id,
            "made_for_kids": rights_record.get("made_for_kids"),
            "synthetic_disclosure_submitted": rights_record.get("synthetic_disclosure") is True,
            "youtube_license": rights_record.get("youtube_license"),
        }
        local[key] = {"state": state, "track": track, "folder": folder}
        group_key = f"{track['collection']}/{track['edition']}"
        groups.setdefault(group_key, {"playlist_id": pid, "items": []})["items"].append(
            (track["order"], state["video_id"], item_id, key))

    session = requests.Session()
    session.headers["Authorization"] = f"Bearer {access}"
    remote_videos = {}
    video_ids = list(expected_videos)
    for batch in pages(video_ids):
        result = api_json(session, "GET", "videos", "Reconcile videos",
                          params={"part": "id,snippet,status,processingDetails", "id": ",".join(batch)})
        for item in result.get("items", []):
            remote_videos[item["id"]] = item

    video_checks = []
    for video_id, expected in expected_videos.items():
        expected["channel_id"] = args.channel
        item = remote_videos.get(video_id)
        mismatches = []
        check = None
        attempts = 0
        for attempt, delay in enumerate((0, 2, 5, 10, 20, 30), start=1):
            if attempt > 1:
                time.sleep(delay)
                result = api_json(session, "GET", "videos", "Retry reconcile video readback",
                                  params={"part": "id,snippet,status,processingDetails", "id": video_id})
                rows = result.get("items", [])
                item = rows[0] if len(rows) == 1 else None
            elif item is None:
                result = api_json(session, "GET", "videos", "Retry missing reconcile video",
                                  params={"part": "id,snippet,status,processingDetails", "id": video_id})
                rows = result.get("items", [])
                item = rows[0] if len(rows) == 1 else None
            check, mismatches = check_video_item(item, expected)
            attempts = attempt
            if not mismatches:
                break
        check["readback_attempts"] = attempts
        check["mismatch_fields"] = mismatches
        video_checks.append(check)
        if mismatches:
            errors.append(f"{expected['key']}: YouTube video readback differs after {attempts} attempts ({', '.join(mismatches)})")

    playlist_ids = sorted({value["playlist_id"] for value in expected_videos.values()})
    remote_playlists = {}
    for batch in pages(playlist_ids):
        result = api_json(session, "GET", "playlists", "Reconcile playlists",
                          params={"part": "id,snippet,status", "id": ",".join(batch)})
        for item in result.get("items", []):
            remote_playlists[item["id"]] = item

    playlist_checks = []
    item_checks = []
    for group_key, group in groups.items():
        pid = group["playlist_id"]
        spec_track = next(local[key]["track"] for _order, _vid, _iid, key in group["items"])
        spec = playlist_spec(spec_track)
        playlist = remote_playlists.get(pid)
        if not playlist:
            errors.append(f"{group_key}: playlist {pid} missing from API readback")
            continue
        snippet = playlist.get("snippet", {})
        privacy = playlist.get("status", {}).get("privacyStatus")
        check = {"key": group_key, "playlist_id": pid,
                 "channel_ok": snippet.get("channelId") == args.channel,
                 "title_ok": snippet.get("title") == spec["title"],
                 "description_ok": snippet.get("description") == spec["description"],
                 "visibility": privacy}
        playlist_checks.append(check)
        if not check["channel_ok"] or not check["title_ok"] or not check["description_ok"] or privacy != "public":
            errors.append(f"{group_key}: playlist metadata/privacy readback differs")

        expected = sorted(group["items"])
        expected_video_order = [video_id for _position, video_id, _item_id, _key in expected]
        all_items = list_playlist_items(session, pid)
        all_items.sort(key=lambda row: int(row["snippet"].get("position", 0)))
        actual_video_order = [row.get("contentDetails", {}).get("videoId")
                              or row.get("snippet", {}).get("resourceId", {}).get("videoId")
                              for row in all_items]
        if actual_video_order != expected_video_order:
            errors.append(f"{group_key}: playlist order or membership differs from catalog order")
        item_by_id = {row["id"]: row for row in all_items}
        for position, video_id, item_id, key in expected:
            row = item_by_id.get(item_id)
            video_ref = (row or {}).get("contentDetails", {}).get("videoId") or \
                (row or {}).get("snippet", {}).get("resourceId", {}).get("videoId")
            item_ok = bool(row and row.get("snippet", {}).get("playlistId") == pid
                           and video_ref == video_id and int(row["snippet"].get("position", -1)) >= 0)
            item_checks.append({"key": key, "playlist_item_id": item_id,
                                "video_id": video_id, "playlist_id": pid,
                                "position": int(row["snippet"].get("position", -1)) if row else None,
                                "verified": item_ok})
            if not item_ok:
                errors.append(f"{key}: playlist item readback differs")
            else:
                state = local[key]["state"]
                actual_position = int(row["snippet"].get("position", -1))
                if state.get("playlist_position") != actual_position:
                    state["playlist_position"] = actual_position
                    state["remote_reconciled_at"] = datetime.now(timezone.utc).isoformat()
                    write_private(local[key]["folder"] / "upload.json", state)

    page_checks = []
    if args.check_pages:
        unique = {}
        for key, value in local.items():
            track = value["track"]
            unique.setdefault(track["suttaUrl"], (track["collection"], track["uid"], key))
        for url, (collection, uid, key) in unique.items():
            response = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
            identity_ok = uid.lower() in response.text.lower()
            final_ok = response.url.rstrip("/") == url.rstrip("/")
            page_checks.append({"url": url, "status": response.status_code,
                                "uid_marker": identity_ok, "canonical_route": final_ok})
            if response.status_code != 200 or not identity_ok or not final_ok:
                errors.append(f"{key}: sutta page route did not resolve to the expected UID")

    report = {
        "schema": 1, "checked_at": datetime.now(timezone.utc).isoformat(),
        "channel_id": args.channel, "videos_checked": len(video_checks),
        "playlists_checked": len(playlist_checks), "playlist_items_checked": len(item_checks),
        "sutta_pages_checked": len(page_checks), "status": "pass" if not errors else "fail",
        "errors": errors, "videos": video_checks, "playlists": playlist_checks,
        "playlist_items": item_checks, "sutta_pages": page_checks,
    }
    write_private(RECONCILIATION_PATH, report)
    print(json.dumps({"status": report["status"], "videos": len(video_checks),
                      "playlists": len(playlist_checks), "playlist_items": len(item_checks),
                      "sutta_pages": len(page_checks), "errors": errors}, ensure_ascii=False))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
