#!/usr/bin/env python3
"""Upload one rendered edition privately and reclaim its verified MP4."""
import argparse
import fcntl
import json
from pathlib import Path
import re
import time
from urllib.parse import urlsplit

import requests

from youtube_auth import API, channel, client_config, token_request, write_private
from youtube_render import EDITIONS, WORK, sha256

UPLOAD = "https://youtube.googleapis.com/upload/youtube/v3"
CHUNK = 8 * 1024 * 1024
PLAYLISTS_PATH = WORK / "playlists.json"
COLLECTION_TITLES = {
    "dn": ("Dīgha Nikāya", "Trường Bộ"),
    "mn": ("Majjhima Nikāya", "Trung Bộ"),
    "sn": ("Saṃyutta Nikāya", "Tương Ưng Bộ"),
    "an": ("Aṅguttara Nikāya", "Tăng Chi Bộ"),
    "kn": ("Khuddaka Nikāya", "Tiểu Bộ"),
}
PLAYLIST_EDITION_LABELS = {
    "original": "Kinh văn Việt 2026",
    "children": "Diễn giải cho trẻ em",
    "adults": "Diễn giải cho người trưởng thành",
    "older-adults": "Diễn giải cho người lớn tuổi",
    "english-standard": "English Audio",
}
ALLOWED_COVER_LICENSES = {"CC0-1.0", "PD", "CC-BY-1.0", "CC-BY-2.0", "CC-BY-2.5",
                          "CC-BY-3.0", "CC-BY-4.0"}


def check(response, action):
    if not response.ok:
        try:
            reason = response.json()["error"]["errors"][0]["reason"]
        except (ValueError, KeyError, IndexError, TypeError):
            reason = "unknown"
        raise SystemExit(f"{action} failed (HTTP {response.status_code}, {reason}).")


def api_json(session, method, resource, action, *, params=None, payload=None):
    response = session.request(method, f"{API}/{resource}", params=params, json=payload,
                               timeout=30, allow_redirects=False)
    check(response, action)
    return response.json()


def playlist_spec(track):
    pali, vietnamese = COLLECTION_TITLES[track["collection"]]
    edition = PLAYLIST_EDITION_LABELS[track["edition"]]
    title = f"{pali} · {edition}" if track["language"] == "en" else f"{vietnamese} · {edition}"
    description = (
        "Sutta audio in catalog order. Read and compare texts at "
        f"https://streamentry.github.io/kinh-tang-pali/sutta/{track['collection']}/"
    )
    return {"key": f"{track['collection']}/{track['edition']}", "title": title,
            "description": description}


def video_description(track, edition, artwork, playlist_id):
    lines = [
        f"Read the sutta: {track['suttaUrl']}",
        f"Continue listening: https://www.youtube.com/playlist?list={playlist_id}",
    ]
    if track["language"] == "en":
        if "english-sujato" in track["sourceKinds"]:
            lines.append("English translation: Bhikkhu Sujato, sourced from SuttaCentral.")
        if "english-project" in track["sourceKinds"]:
            lines.append("Published English fill: Kinh Tạng Pāli project.")
        lines.append("Synthetic narration: Gemini text-to-speech.")
    else:
        lines.extend([
            f"{edition} · {track['collectionTitle']}",
            "Giọng đọc tổng hợp bằng Gemini.",
        ])
    if artwork["kind"] == "registered-cover":
        attribution = f"{artwork['author']} · {artwork['source_page']} · {artwork['license_url'] or artwork['license']}"
        lines.append(f"Image: {attribution}" if track["language"] == "en" else f"Ảnh: {attribution}")
    elif artwork["kind"] == "project-title-card":
        lines.append("Visual: original Kinh Tạng Pāli project title card (MIT).")
    else:
        raise SystemExit("Rendered artwork kind is not recognized.")
    return "\n".join(lines)


def video_title(track, edition):
    suffix = f" ({track['uid'].upper()}) · {edition}"
    available = 100 - len(suffix)
    base = track["title"].strip()
    if len(base) > available:
        head = base[:available - 1]
        if " " in head:
            head = head.rsplit(" ", 1)[0]
        base = head.rstrip(" ,;:—–-") + "…"
    title = base + suffix
    if len(title) > 100:
        raise SystemExit("Video title cannot fit its UID and edition within YouTube's 100-character limit.")
    return title


def list_playlist_items(session, playlist_id, video_id=None, *, wait_for_item=False):
    delays = (0, 1, 2, 4, 8, 15, 30) if (video_id or wait_for_item) else (0, 1, 2, 4, 8)
    for delay in delays:
        if delay:
            time.sleep(delay)
        items = []
        page_token = None
        try:
            while True:
                params = {"part": "id,snippet,contentDetails", "playlistId": playlist_id, "maxResults": 50}
                if video_id:
                    params["videoId"] = video_id
                if page_token:
                    params["pageToken"] = page_token
                result = api_json(session, "GET", "playlistItems", "List playlist items", params=params)
                items.extend(result.get("items", []))
                page_token = result.get("nextPageToken")
                if video_id or not page_token:
                    break
            if items or not wait_for_item:
                return items
        except SystemExit as exc:
            if "HTTP 404, playlistNotFound" not in str(exc) or delay == delays[-1]:
                raise
    return []


def list_channel_playlists(session):
    items = []
    page_token = None
    while True:
        params = {"part": "snippet,status", "mine": "true", "maxResults": 50}
        if page_token:
            params["pageToken"] = page_token
        result = api_json(session, "GET", "playlists", "List channel playlists", params=params)
        items.extend(result.get("items", []))
        page_token = result.get("nextPageToken")
        if not page_token:
            return items


def load_playlist_catalog(channel_id):
    if PLAYLISTS_PATH.exists():
        data = json.loads(PLAYLISTS_PATH.read_text())
        if data.get("channel_id") != channel_id:
            raise SystemExit("Playlist catalog belongs to a different YouTube channel.")
        return data
    return {"channel_id": channel_id, "playlists": {}}


def save_playlist_catalog(data):
    write_private(PLAYLISTS_PATH, data)


def ensure_playlist(session, track, catalog, save_catalog):
    spec = playlist_spec(track)
    record = catalog["playlists"].get(spec["key"])
    if record:
        result = api_json(session, "GET", "playlists", "Verify playlist",
                          params={"part": "snippet,status", "id": record["id"]})
        items = result.get("items", [])
        if (len(items) != 1 or items[0]["snippet"].get("channelId") != catalog["channel_id"]
                or items[0]["snippet"].get("title") != spec["title"]
                or items[0]["snippet"].get("description") != spec["description"]):
            raise SystemExit(f"Stored playlist identity differs for {spec['key']}.")
        record["privacy_status"] = items[0]["status"].get("privacyStatus")
        if record.get("item_count") is None:
            record["item_count"] = len(list_playlist_items(session, record["id"]))
        save_catalog()
        return record

    matches = [item for item in list_channel_playlists(session)
               if item["snippet"].get("channelId") == catalog["channel_id"]
               and item["snippet"].get("title") == spec["title"]]
    if len(matches) > 1:
        raise SystemExit(f"Multiple channel playlists have title {spec['title']!r}.")
    if matches:
        item = matches[0]
        item_count = len(list_playlist_items(session, item["id"]))
    else:
        item = api_json(session, "POST", "playlists", "Create private playlist",
                        params={"part": "snippet,status"},
                        payload={"snippet": {"title": spec["title"],
                                             "description": spec["description"],
                                             "defaultLanguage": track["language"]},
                                 "status": {"privacyStatus": "private"}})
        item_count = 0
    record = {"id": item["id"], "title": spec["title"],
              "privacy_status": item["status"].get("privacyStatus"),
              "item_count": item_count}
    catalog["playlists"][spec["key"]] = record
    save_catalog()
    return record


def playlist_position(track):
    inventory = json.loads((WORK / "inventory.json").read_text())
    group = [row for row in inventory["tracks"]
             if row["collection"] == track["collection"] and row["edition"] == track["edition"]]
    for position, row in enumerate(group):
        if row["key"] == track["key"]:
            return position
    raise SystemExit(f"Track is missing from its playlist order: {track['key']}")


def ensure_playlist_item(session, track, playlist, state, save_upload, save_catalog):
    matches = list_playlist_items(session, playlist["id"], state["video_id"])
    if len(matches) > 1:
        raise SystemExit(f"Duplicate video entries found in {playlist['title']}.")
    if matches:
        item = matches[0]
        if item["snippet"].get("playlistId") != playlist["id"]:
            raise SystemExit("Playlist item readback points to another playlist.")
        state["playlist_item_id"] = item["id"]
        state["playlist_position"] = int(item["snippet"].get("position", 0))
        state["playlist_verified"] = True
        save_upload()
        return

    target_position = playlist_position(track)
    position = min(target_position, int(playlist["item_count"]))
    state["playlist_insert_pending"] = True
    save_upload()
    item = api_json(session, "POST", "playlistItems", "Insert playlist item",
                    params={"part": "snippet"},
                    payload={"snippet": {"playlistId": playlist["id"],
                                         "position": position,
                                         "resourceId": {"kind": "youtube#video",
                                                        "videoId": state["video_id"]}}})
    if item["snippet"].get("playlistId") != playlist["id"]:
        raise SystemExit("Inserted playlist item does not match its target playlist.")
    readback = list_playlist_items(session, playlist["id"], state["video_id"], wait_for_item=True)
    if (len(readback) != 1 or readback[0]["id"] != item["id"]
            or readback[0]["snippet"].get("playlistId") != playlist["id"]
            or readback[0]["contentDetails"].get("videoId") != state["video_id"]):
        raise SystemExit("Playlist item readback did not confirm exactly one matching video.")
    state["playlist_item_id"] = readback[0]["id"]
    state["playlist_position"] = int(readback[0]["snippet"].get("position", position))
    state["playlist_verified"] = True
    state.pop("playlist_insert_pending", None)
    playlist["item_count"] = int(playlist["item_count"]) + 1
    save_upload()
    save_catalog()


def set_thumbnail(session, video_id, thumbnail_path, expected_sha256, state, save):
    if not thumbnail_path.is_file() or sha256(thumbnail_path) != expected_sha256:
        raise SystemExit("Rendered thumbnail is missing or its hash changed.")
    if state.get("thumbnail_set"):
        return
    state["thumbnail_set_pending"] = True
    save()
    response = session.post(f"{UPLOAD}/thumbnails/set", params={"videoId": video_id},
                            headers={"Content-Type": "image/jpeg"},
                            data=thumbnail_path.read_bytes(), timeout=60, allow_redirects=False)
    check(response, "Set custom thumbnail")
    payload = response.json()
    rows = payload.get("items", [])
    if (payload.get("kind") != "youtube#thumbnailSetResponse"
            or not any(any(key in row for key in ("default", "medium", "high", "standard", "maxres", "fhd", "qhd", "uhd"))
                       for row in rows)):
        raise SystemExit("Thumbnail response did not confirm the requested video.")
    state["thumbnail_sha256"] = expected_sha256
    state["thumbnail_set"] = True
    state.pop("thumbnail_set_pending", None)
    state["thumbnail_response"] = payload
    save()


def update_video_privacy(session, video_id, privacy, rights):
    current = api_json(session, "GET", "videos", "Read video status before update",
                       params={"part": "status", "id": video_id})
    items = current.get("items", [])
    if len(items) != 1:
        raise SystemExit("Video status readback was missing before privacy update.")
    current_status = items[0].get("status", {})
    required_fields = ("embeddable", "publicStatsViewable")
    if any(field not in current_status for field in required_fields):
        raise SystemExit("Video status omitted fields required to preserve its current settings.")
    status = {
        "privacyStatus": privacy,
        "license": rights["youtube_license"],
        "embeddable": current_status["embeddable"],
        "publicStatsViewable": current_status["publicStatsViewable"],
        "selfDeclaredMadeForKids": current_status.get(
            "selfDeclaredMadeForKids", rights["made_for_kids"]),
        "containsSyntheticMedia": current_status.get(
            "containsSyntheticMedia", rights["synthetic_disclosure"]),
    }
    if "publishAt" in current_status:
        status["publishAt"] = current_status["publishAt"]
    updated = api_json(session, "PUT", "videos", f"Set video {privacy}",
                       params={"part": "status"},
                       payload={"id": video_id, "status": status})
    updated_status = updated.get("status", {})
    if (updated_status.get("privacyStatus") != privacy
            or updated_status.get("license") != rights["youtube_license"]
            or updated_status.get("embeddable") != status["embeddable"]
            or updated_status.get("publicStatsViewable") != status["publicStatsViewable"]
            or any(field in updated_status and updated_status[field] != value
                   for field, value in status.items())):
        raise SystemExit("YouTube status update did not preserve and apply the requested settings.")
    return updated


def update_video_metadata(session, video_id, snippet):
    return api_json(session, "PUT", "videos", "Update video metadata",
                    params={"part": "snippet"},
                    payload={"id": video_id, "snippet": snippet})


def update_playlist_privacy(session, playlist_id, track, privacy):
    spec = playlist_spec(track)
    return api_json(session, "PUT", "playlists", f"Set playlist {privacy}",
                    params={"part": "snippet,status"},
                    payload={"id": playlist_id,
                             "snippet": {"title": spec["title"], "description": spec["description"],
                                         "defaultLanguage": track["language"]},
                             "status": {"privacyStatus": privacy}})


def transfer(session, path, state, save, metadata):
    size = path.stat().st_size
    if "session" not in state:
        if state.get("initiation_pending"):
            raise SystemExit("Upload initiation outcome is unknown. Reconcile in Studio before retrying.")
        state["initiation_pending"] = True
        save()
        response = session.post(f"{UPLOAD}/videos",
            params={"part": "snippet,status", "uploadType": "resumable", "notifySubscribers": "false"},
            headers={"X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/mp4"},
            json=metadata, timeout=30, allow_redirects=False)
        if 400 <= response.status_code < 500:
            state["initiation_pending"] = False
            save()
        check(response, "Start upload")
        location = response.headers["Location"]
        target = urlsplit(location)
        if target.scheme != "https" or target.hostname not in {"youtube.googleapis.com", "www.googleapis.com"}:
            raise SystemExit("Upload session host is unexpected.")
        state["session"] = location
        save()

    location = state["session"]
    response = session.put(location, headers={"Content-Range": f"bytes */{size}"}, data=b"",
                           timeout=45, allow_redirects=False)
    with path.open("rb") as media:
        while response.status_code == 308:
            received = response.headers.get("Range")
            match = re.fullmatch(r"bytes=0-(\d+)", received) if received else None
            if received and not match:
                raise SystemExit("Unexpected upload byte range.")
            offset = int(match[1]) + 1 if match else 0
            if offset >= size:
                raise SystemExit("Upload completion is ambiguous. Reconcile before retrying.")
            state["offset"] = offset
            save()
            media.seek(offset)
            payload = media.read(CHUNK)
            response = session.put(location, data=payload, headers={
                "Content-Range": f"bytes {offset}-{offset + len(payload) - 1}/{size}",
                "Content-Type": "video/mp4"}, timeout=120, allow_redirects=False)
            if response.status_code == 308 and response.headers.get("Range") == received:
                raise SystemExit("Upload made no progress. Resume the saved session later.")
    check(response, "Transfer video")
    state["video_id"] = response.json()["id"]
    state.pop("session", None)
    save()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("track")
    parser.add_argument("--client", required=True, type=Path)
    parser.add_argument("--channel", required=True)
    parser.add_argument("--rights", required=True, type=Path)
    parser.add_argument("--publish", action="store_true",
                        help="Make the processed video and its playlist public after private checks pass.")
    args = parser.parse_args()
    if not re.fullmatch(r"(dn|mn|sn|an|kn)/[a-z0-9.-]+/[a-z-]+", args.track):
        raise SystemExit("Invalid inventory key.")
    folder = WORK / "renders" / args.track
    evidence = json.loads((folder / "render.json").read_text())
    track = evidence["track"]
    rights = json.loads(args.rights.read_text()).get(args.track, {})
    cover = track.get("cover") or {}
    image_basis = rights.get("image_basis") or {}
    artwork = evidence.get("artwork")
    if not artwork and cover.get("license") in ALLOWED_COVER_LICENSES:
        artwork = {"kind": "registered-cover", "license": cover["license"],
                   "sha256": cover["sha256"], "asset": cover["asset"],
                   "author": cover["author"], "source_page": cover["sourcePage"],
                   "license_url": cover.get("licenseUrl")}
    artwork_match = bool(artwork and image_basis.get("kind", artwork["kind"]) == artwork["kind"]
                         and image_basis.get("license") == artwork.get("license"))
    if artwork and artwork["kind"] == "registered-cover":
        artwork_match = artwork_match and artwork.get("sha256") == cover.get("sha256") \
            and artwork.get("license") == cover.get("license") \
            and image_basis.get("sha256") == artwork.get("sha256")
    elif artwork and artwork["kind"] == "project-title-card":
        artwork_match = artwork_match and artwork.get("id") == "youtube-title-card-v1" \
            and artwork.get("license") == "MIT" \
            and image_basis.get("source_sha256") == artwork.get("source_sha256")
    audio_basis = rights.get("audio_basis") or {}
    text_basis = rights.get("text_basis") or {}
    source_kinds = set(track.get("sourceKinds", []))
    if "english-sujato" in source_kinds:
        raise SystemExit(
            "YouTube upload held: the canonical track includes Bhikkhu Sujato's English translation, "
            "whose license is NOASSERTION; no documented redistribution permission is recorded."
        )
    third_party_text = text_basis.get("third_party", [])
    unasserted_text = [item for item in third_party_text
                       if not item.get("license") or item.get("license") == "NOASSERTION"]
    if unasserted_text:
        layers = ", ".join(item.get("layer", "unknown source") for item in unasserted_text)
        raise SystemExit(
            f"YouTube upload held: {layers} has NOASSERTION and no documented redistribution "
            "permission is recorded."
        )
    expected_audio_parts = [part["sha256"] for part in track.get("parts", [])]
    rights_audio_parts = [part.get("sha256") for part in audio_basis.get("parts", [])]
    expected_made_for_kids = track["edition"] == "children"
    if (track["key"] != args.track or rights.get("channel") != args.channel
            or rights.get("video_sha256") != evidence["video_sha256"]
            or rights.get("thumbnail_sha256") != evidence["thumbnail_sha256"]
            or not all(rights.get(key) for key in ("audio_basis", "image_basis", "editor"))
            or rights_audio_parts != expected_audio_parts
            or audio_basis.get("source_kinds") != track["sourceKinds"]
            or text_basis.get("source_kinds") != track["sourceKinds"]
            or not artwork_match
            or (artwork["kind"] == "registered-cover" and artwork.get("license") not in ALLOWED_COVER_LICENSES)
            or (artwork["kind"] == "project-title-card" and artwork.get("license") != "MIT")
            or rights.get("youtube_license") not in {"youtube", "creativeCommon"}
            or rights.get("made_for_kids") is not expected_made_for_kids
            or rights.get("synthetic_disclosure") is not True):
        raise SystemExit("YouTube rights and audience record missing for this exact render and channel.")
    saved = json.loads((WORK / "oauth-token.json").read_text())
    client = client_config(args.client)
    if client["client_id"] != saved["client_id"] or saved["channel_id"] != args.channel:
        raise SystemExit("Stored OAuth identity differs from the requested client or channel.")
    token = token_request(client, {"grant_type": "refresh_token", "refresh_token": saved["refresh_token"]})
    if channel(token["access_token"])["id"] != args.channel:
        raise SystemExit("Live OAuth channel does not match the configured channel.")
    session = requests.Session()
    session.headers["Authorization"] = f"Bearer {token['access_token']}"
    edition = EDITIONS[track["edition"]]
    title = video_title(track, edition)
    ledger = folder / "upload.json"
    with (WORK / "upload.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        state = json.loads(ledger.read_text()) if ledger.exists() else {
            "channel": args.channel, "video_sha256": evidence["video_sha256"]}
        if state["channel"] != args.channel or state["video_sha256"] != evidence["video_sha256"]:
            raise SystemExit("Upload record differs from the requested channel or render.")

        def save():
            write_private(ledger, state)

        catalog = load_playlist_catalog(args.channel)

        def save_catalog():
            save_playlist_catalog(catalog)

        playlist = ensure_playlist(session, track, catalog, save_catalog)
        description = video_description(track, edition, artwork, playlist["id"])
        snippet = {"title": title, "description": description, "categoryId": "27",
                   "defaultLanguage": track["language"], "defaultAudioLanguage": track["language"]}
        metadata = {"snippet": snippet,
                    "status": {"privacyStatus": "private", "license": rights["youtube_license"],
                               "embeddable": True, "publicStatsViewable": True,
                               "selfDeclaredMadeForKids": rights["made_for_kids"],
                               "containsSyntheticMedia": rights["synthetic_disclosure"]}}

        video = folder / "video.mp4"
        thumbnail = folder / "thumbnail.jpg"
        if not state.get("video_id"):
            if not video.is_file() or sha256(video) != state["video_sha256"]:
                raise SystemExit("Rendered MP4 is missing or its hash changed.")
            transfer(session, video, state, save, metadata)

        response = session.get(f"{API}/videos", params={
            "part": "snippet,status,processingDetails", "id": state["video_id"]}, timeout=30)
        check(response, "Verify uploaded video")
        items = response.json().get("items", [])
        if len(items) != 1 or items[0]["snippet"].get("channelId") != args.channel:
            raise SystemExit("Video readback did not confirm the channel.")
        item = items[0]
        state["processing"] = item.get("processingDetails", {}).get("processingStatus")
        state["visibility"] = item["status"].get("privacyStatus")
        save()
        if state["processing"] != "succeeded":
            raise SystemExit(f"Video processing is {state['processing']!r}; preserve local files and retry readback later.")
        if item["snippet"].get("title") != title or item["snippet"].get("description") != description:
            update_video_metadata(session, state["video_id"], snippet)
            response = session.get(f"{API}/videos", params={
                "part": "snippet,status,processingDetails", "id": state["video_id"]}, timeout=30)
            check(response, "Verify updated video metadata")
            items = response.json().get("items", [])
            if (len(items) != 1 or items[0]["snippet"].get("channelId") != args.channel
                    or items[0]["snippet"].get("title") != title
                    or items[0]["snippet"].get("description") != description):
                raise SystemExit("Updated video metadata did not match the intended title and description.")
            item = items[0]
        if state["visibility"] not in {"private", "public"}:
            raise SystemExit(f"Unexpected video visibility {state['visibility']!r}.")

        if not state.get("thumbnail_set"):
            set_thumbnail(session, state["video_id"], thumbnail, evidence["thumbnail_sha256"], state, save)
        state["playlist_id"] = playlist["id"]
        save()
        ensure_playlist_item(session, track, playlist, state, save, save_catalog)

        if args.publish:
            if (state["visibility"] != "public"
                    or item.get("status", {}).get("license") != rights["youtube_license"]):
                update_video_privacy(session, state["video_id"], "public", rights)
            if playlist.get("privacy_status") != "public":
                updated_playlist = update_playlist_privacy(session, playlist["id"], track, "public")
                playlist["privacy_status"] = updated_playlist.get("status", {}).get("privacyStatus")
                save_catalog()
                if playlist["privacy_status"] != "public":
                    raise SystemExit("YouTube did not confirm public playlist visibility in the update response.")

        expected_visibility = "public" if args.publish else "private"
        expected_playlist_visibility = "public" if args.publish else playlist.get("privacy_status")
        item = None
        rows = []
        for attempt, delay in enumerate((0, 2, 5, 10, 20, 30)):
            if delay:
                time.sleep(delay)
            response = session.get(f"{API}/videos", params={
                "part": "snippet,status,processingDetails", "id": state["video_id"]}, timeout=30)
            check(response, "Final video readback")
            items = response.json().get("items", [])
            if len(items) != 1 or items[0]["snippet"].get("channelId") != args.channel:
                raise SystemExit("Final video readback did not confirm the target channel.")
            item = items[0]
            playlist_result = api_json(session, "GET", "playlists", "Final playlist readback",
                                       params={"part": "snippet,status", "id": playlist["id"]})
            rows = playlist_result.get("items", [])
            if len(rows) != 1 or rows[0]["snippet"].get("channelId") != args.channel:
                raise SystemExit("Final playlist readback did not confirm the target channel.")
            state["processing"] = item.get("processingDetails", {}).get("processingStatus")
            state["visibility"] = item["status"].get("privacyStatus")
            state["youtube_license"] = item["status"].get("license")
            state["made_for_kids"] = item["status"].get("selfDeclaredMadeForKids")
            state["title_verified"] = item["snippet"].get("title") == title
            state["description_verified"] = item["snippet"].get("description") == description
            state["thumbnail_verified"] = bool(state.get("thumbnail_set") and item["snippet"].get("thumbnails"))
            state["playlist_visibility"] = rows[0]["status"].get("privacyStatus")
            state["playlist_verified"] = bool(state.get("playlist_item_id"))
            state["playlist_title_verified"] = rows[0]["snippet"].get("title") == playlist["title"]
            save()
            if (state["visibility"] == expected_visibility
                    and state["youtube_license"] == rights["youtube_license"]
                    and state["playlist_visibility"] == expected_playlist_visibility):
                break

        if (state["processing"] != "succeeded" or state["visibility"] != expected_visibility
                or state["playlist_visibility"] != expected_playlist_visibility
                or state["youtube_license"] != rights["youtube_license"]
                or state["made_for_kids"] is not rights["made_for_kids"]
                or not state["title_verified"] or not state["description_verified"]
                or not state["thumbnail_verified"] or not state["playlist_verified"]
                or not state["playlist_title_verified"]):
            raise SystemExit("Final YouTube metadata, privacy, thumbnail, or playlist verification failed.")

        if video.is_file() and sha256(video) == state["video_sha256"]:
            video.unlink()
        if thumbnail.is_file() and sha256(thumbnail) == evidence["thumbnail_sha256"]:
            thumbnail.unlink()
        state["local_render_removed"] = not video.exists() and not thumbnail.exists()
        save()
        if not state["local_render_removed"]:
            raise SystemExit("YouTube checks passed, but the exact local render files were not removed.")
    print(json.dumps({"video_id": state["video_id"], "url": f"https://www.youtube.com/watch?v={state['video_id']}",
                      "processing": state["processing"], "visibility": state["visibility"],
                      "youtube_license": state["youtube_license"],
                      "playlist_id": state.get("playlist_id"), "playlist_verified": state.get("playlist_verified"),
                      "thumbnail_verified": state.get("thumbnail_verified"),
                      "local_render_removed": state.get("local_render_removed", False)}))


if __name__ == "__main__":
    main()
