#!/usr/bin/env python3
"""Export a public, text-only index from verified local YouTube upload records."""
import json
from datetime import datetime, timezone
from pathlib import Path

from youtube_render import ROOT, WORK
from youtube_upload import EDITIONS, PLAYLIST_EDITION_LABELS, playlist_spec, video_description, video_title

OUTPUT = ROOT / "docs/youtube-audio-publication-index-2026-12.json"
CHANNEL = "UC6CbNyyPUk8qxAKAVaFVoQA"


def read_json(path):
    return json.loads(path.read_text())


def artwork_for(render, track):
    artwork = render.get("artwork")
    if artwork:
        return artwork
    cover = track.get("cover") or {}
    return {
        "kind": "registered-cover", "license": cover.get("license"),
        "sha256": cover.get("sha256"), "asset": cover.get("asset"),
        "author": cover.get("author"), "source_page": cover.get("sourcePage"),
        "license_url": cover.get("licenseUrl"),
    }


def main():
    inventory = read_json(WORK / "inventory.json")
    progress = read_json(WORK / "progress.json")
    playlists = read_json(WORK / "playlists.json")
    rights_by_track = read_json(WORK / "youtube-rights.json")
    reconciliation = read_json(WORK / "reconciliation.json")
    if progress.get("channel") != CHANNEL or playlists.get("channel_id") != CHANNEL:
        raise SystemExit("Local YouTube records do not match the configured channel.")

    items = []
    for track in inventory["tracks"]:
        key = track["key"]
        record = progress.get("tracks", {}).get(key)
        if not record or record.get("status") not in {"public", "already-public"}:
            continue
        folder = WORK / "renders" / key
        state = read_json(folder / "upload.json")
        render = read_json(folder / "render.json")
        playlist_key = f"{track['collection']}/{track['edition']}"
        playlist = playlists.get("playlists", {}).get(playlist_key)
        if playlist is None:
            raise SystemExit(f"Published track has no playlist record: {key}")
        required = (
            state.get("channel") == CHANNEL,
            state.get("processing") == "succeeded",
            state.get("visibility") == "public",
            state.get("playlist_visibility") == "public",
            state.get("playlist_verified") is True,
            state.get("playlist_title_verified") is True,
            state.get("thumbnail_verified") is True,
            state.get("title_verified") is True,
            state.get("description_verified") is True,
            state.get("local_render_removed") is True,
            not (folder / "video.mp4").exists(),
            not (folder / "thumbnail.jpg").exists(),
            playlist.get("id") == state.get("playlist_id"),
            playlist.get("privacy_status") == "public",
            state.get("video_id") == record.get("video_id"),
        )
        if not all(required):
            raise SystemExit(f"Public-index gate failed for {key}.")

        spec = playlist_spec(track)
        rights = rights_by_track.get(key, {})
        title = video_title(track, EDITIONS[track["edition"]])
        if len(title) > 100:
            raise SystemExit(f"Video title exceeds the platform limit for {key}.")
        artwork = artwork_for(render, track)
        description = video_description(track, EDITIONS[track["edition"]], artwork, playlist["id"])
        if len(description) > 5000 or not state.get("description_verified"):
            raise SystemExit(f"Video description verification failed for {key}.")
        items.append({
            "key": key,
            "collection": track["collection"],
            "uid": track["uid"],
            "edition": track["edition"],
            "edition_label": PLAYLIST_EDITION_LABELS[track["edition"]],
            "language": track["language"],
            "title": title,
            "description": description,
            "video_id": state["video_id"],
            "video_url": f"https://www.youtube.com/watch?v={state['video_id']}",
            "playlist_id": playlist["id"],
            "playlist_title": spec["title"],
            "playlist_url": f"https://www.youtube.com/playlist?list={playlist['id']}",
            "sutta_url": track["suttaUrl"],
            "processing_status": state["processing"],
            "video_visibility": state["visibility"],
            "playlist_visibility": state["playlist_visibility"],
            "thumbnail_verified": state["thumbnail_verified"],
            "playlist_position": state.get("playlist_position"),
            "video_sha256": state["video_sha256"],
            "thumbnail_sha256": state["thumbnail_sha256"],
            "artwork": artwork,
            "source_kinds": track["sourceKinds"],
            "source_rights": rights.get("text_basis", {}),
            "made_for_kids": state.get("made_for_kids"),
            "synthetic_narration_disclosed": rights.get("synthetic_disclosure") is True,
            "youtube_license": rights.get("youtube_license"),
            "audio_review_status": track.get("reviewStatus", "pending"),
            "published_or_reconciled_at": record.get("completed_at") or record.get("reconciled_at"),
            "local_render_removed": state["local_render_removed"],
        })

    if (reconciliation.get("status") != "pass"
            or reconciliation.get("videos_checked") != len(items)
            or reconciliation.get("playlist_items_checked") != len(items)
            or reconciliation.get("errors")):
        raise SystemExit("The latest API reconciliation does not cover the complete publication index.")

    data = {
        "schema": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "channel_id": CHANNEL,
        "inventory_tracks": len(inventory["tracks"]),
        "published_tracks": len(items),
        "remaining_tracks": len(inventory["tracks"]) - len(items),
        "rights_note": "This publication index records project decisions and source attribution; it does not change third-party license declarations or represent written rights-holder permission.",
        "audio_review_note": "Technical upload and player verification do not establish human review of the spoken content.",
        "api_reconciliation": {
            "status": reconciliation["status"],
            "checked_at": reconciliation["checked_at"],
            "videos_checked": reconciliation["videos_checked"],
            "playlists_checked": reconciliation["playlists_checked"],
            "playlist_items_checked": reconciliation["playlist_items_checked"],
            "sutta_pages_checked": reconciliation["sutta_pages_checked"],
        },
        "items": items,
    }
    OUTPUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"path": str(OUTPUT), "published_tracks": len(items),
                      "remaining_tracks": data["remaining_tracks"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
