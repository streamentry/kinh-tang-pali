#!/usr/bin/env python3
"""Migrate already-public videos to YouTube Creative Commons without reuploading media."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import atexit
import fcntl
import json
from pathlib import Path
import time

import requests

from youtube_auth import channel, client_config, token_request, write_private
from youtube_render import WORK
from youtube_upload import api_json, update_video_privacy

CHANNEL = "UC6CbNyyPUk8qxAKAVaFVoQA"
TARGET_LICENSE = "creativeCommon"
SOURCE_LICENSES = {"CC0-1.0", "PD", "CC-BY-1.0", "CC-BY-2.0", "CC-BY-2.5",
                   "CC-BY-3.0", "CC-BY-4.0"}
IMAGE_LICENSES = SOURCE_LICENSES | {"MIT"}
PROGRESS_PATH = WORK / "progress.json"
RIGHTS_PATH = WORK / "youtube-rights.json"
MIGRATION_PATH = WORK / "license-migration.json"
LOCK_PATH = WORK / "batch.lock"


def read_json(path, default=None):
    return json.loads(path.read_text()) if path.is_file() else default


def local_candidates(inventory, progress, rights):
    rows = {track["key"]: track for track in inventory["tracks"]}
    candidates = []
    errors = []
    for key, record in progress.get("tracks", {}).items():
        if record.get("status") not in {"public", "already-public"}:
            continue
        track = rows.get(key)
        upload_path = WORK / "renders" / key / "upload.json"
        upload = read_json(upload_path, {})
        right = rights.get(key, {})
        issues = []
        if not track or not record.get("video_id"):
            issues.append("missing inventory/video identity")
        if right.get("channel") != CHANNEL or record.get("video_sha256") != right.get("video_sha256"):
            issues.append("rights/progress identity mismatch")
        if record.get("thumbnail_sha256") and record.get("thumbnail_sha256") != right.get("thumbnail_sha256"):
            issues.append("thumbnail identity mismatch")
        if right.get("youtube_license") not in {"youtube", TARGET_LICENSE}:
            issues.append("unknown existing YouTube license")
        if (upload.get("processing") != "succeeded" or upload.get("visibility") != "public"
                or upload.get("playlist_visibility") != "public"
                or upload.get("playlist_verified") is not True
                or upload.get("thumbnail_verified") is not True):
            issues.append("local upload evidence is not public and processed")
        if not upload.get("local_render_removed"):
            issues.append("local render cleanup is not recorded")
        if (WORK / "renders" / key / "video.mp4").exists() or (WORK / "renders" / key / "thumbnail.jpg").exists():
            issues.append("completed local render files remain")

        image = right.get("image_basis") or {}
        image_license = image.get("license")
        image_kind = image.get("kind")
        if (not image_kind and image.get("asset") and image.get("sha256")
                and image.get("author") and image.get("source_page")):
            image_kind = "registered-cover"
        elif not image_kind and image_license == "MIT" and image.get("source_sha256"):
            image_kind = "project-title-card"
        if not image_kind and image.get("asset") and image.get("sha256") and image.get("author") and image.get("source_page"):
            image_kind = "registered-cover"
        if not image_kind and image_license == "MIT" and image.get("source_sha256"):
            image_kind = "project-title-card"
        if image_kind == "registered-cover":
            if image_license not in SOURCE_LICENSES or not all(image.get(field) for field in ("sha256", "asset", "author", "source_page")):
                issues.append("unresolved cover license or attribution")
        elif image_kind == "project-title-card":
            if image_license != "MIT" or not image.get("source_sha256"):
                issues.append("unresolved project title-card provenance")
        else:
            issues.append("unknown artwork type")

        text_basis = right.get("text_basis") or {}
        for group in ("project", "third_party"):
            for source in text_basis.get(group, []):
                if source.get("license") not in SOURCE_LICENSES:
                    issues.append(f"unresolved text license: {source.get('layer', group)}")

        if issues:
            errors.append({"key": key, "issues": sorted(set(issues))})
        else:
            candidates.append({
                "key": key,
                "video_id": record["video_id"],
                "old_license": right["youtube_license"],
                "new_license": TARGET_LICENSE,
                "video_sha256": record["video_sha256"],
                "thumbnail_sha256": record.get("thumbnail_sha256"),
                "image_license": image_license,
                "text_source_kinds": track.get("sourceKinds", []),
            })
    order = {track["key"]: track["order"] for track in inventory["tracks"]}
    candidates.sort(key=lambda row: order.get(row["key"], 0))
    return candidates, errors


def write_report(report):
    report["updated_at"] = datetime.now(timezone.utc).isoformat()
    write_private(MIGRATION_PATH, report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", type=Path, help="OAuth desktop client JSON; required for --apply.")
    parser.add_argument("--channel", default=CHANNEL)
    parser.add_argument("--limit", type=int, default=25)
    parser.add_argument("--apply", action="store_true", help="Perform sequential, read-back-verified metadata updates.")
    args = parser.parse_args()
    if args.channel != CHANNEL or args.limit < 1 or args.limit > 25:
        raise SystemExit("Expected the configured channel and a limit from 1 through 25.")

    inventory = read_json(WORK / "inventory.json", {})
    progress = read_json(PROGRESS_PATH, {})
    rights = read_json(RIGHTS_PATH, {})
    if (inventory.get("schema") != 1 or progress.get("channel") != CHANNEL
            or len(inventory.get("tracks", [])) != 11397):
        raise SystemExit("Inventory/progress identity does not match the expected full corpus.")
    candidates, errors = local_candidates(inventory, progress, rights)
    report = {
        "schema": 1,
        "channel_id": CHANNEL,
        "target_license": TARGET_LICENSE,
        "requested_limit": args.limit,
        "local_candidates": len(candidates),
        "local_preflight_errors": errors,
        "image_license_counts": dict(Counter(row["image_license"] for row in candidates)),
        "api_preflight": "not-run",
        "updated": [],
        "failed": [],
        "status": "dry-run" if not args.apply else "preflighting",
    }
    if errors:
        write_report(report)
        raise SystemExit(f"Local CC license preflight found {len(errors)} blocked videos; inspect {MIGRATION_PATH}.")
    if not args.apply:
        pending = [row for row in candidates if row["old_license"] != TARGET_LICENSE]
        report["target_count"] = min(args.limit, len(pending))
        report["target_preview"] = [
            {"key": row["key"], "video_id": row["video_id"], "old_license": row["old_license"]}
            for row in pending[:args.limit]
        ]
        write_report(report)
        print(json.dumps({"status": report["status"], "local_candidates": len(candidates),
                          "target_count": report["target_count"], "report": str(MIGRATION_PATH)}, ensure_ascii=False))
        return

    if not args.client or not args.client.is_file():
        raise SystemExit("--apply requires the OAuth desktop client JSON.")
    if progress.get("channel") != args.channel:
        raise SystemExit("Progress ledger belongs to a different channel.")
    batch_lock = LOCK_PATH.open("a")
    try:
        fcntl.flock(batch_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        batch_lock.close()
        raise SystemExit("Another YouTube batch owns the singleton lock; no license updates were made.") from exc
    def release_batch_lock():
        try:
            fcntl.flock(batch_lock, fcntl.LOCK_UN)
        finally:
            batch_lock.close()
    atexit.register(release_batch_lock)
    client = client_config(args.client)
    saved = read_json(WORK / "oauth-token.json", {})
    if client.get("client_id") != saved.get("client_id") or saved.get("channel_id") != CHANNEL:
        raise SystemExit("OAuth client or token identity differs from the selected channel.")
    access = token_request(client, {"grant_type": "refresh_token", "refresh_token": saved["refresh_token"]})["access_token"]
    if channel(access)["id"] != CHANNEL:
        raise SystemExit("Live OAuth channel differs from the target channel.")

    session = requests.Session()
    session.headers["Authorization"] = f"Bearer {access}"
    remote = {}
    ids = [row["video_id"] for row in candidates]
    for start in range(0, len(ids), 50):
        batch = ids[start:start + 50]
        response = api_json(session, "GET", "videos", "Preflight existing video licenses",
                            params={"part": "id,snippet,status,processingDetails,contentDetails", "id": ",".join(batch)})
        remote.update({item["id"]: item for item in response.get("items", [])})

    blocked = []
    for row in candidates:
        item = remote.get(row["video_id"])
        if not item:
            blocked.append({"key": row["key"], "reason": "videos.list missing video"})
            continue
        status = item.get("status", {})
        details = item.get("contentDetails", {})
        if item.get("snippet", {}).get("channelId") != CHANNEL or status.get("privacyStatus") != "public":
            blocked.append({"key": row["key"], "reason": "wrong channel or non-public video"})
        if item.get("processingDetails", {}).get("processingStatus") != "succeeded":
            blocked.append({"key": row["key"], "reason": "video is not processed"})
        if status.get("license") not in {"youtube", TARGET_LICENSE}:
            blocked.append({"key": row["key"], "reason": "unexpected current YouTube license"})
        if details.get("licensedContent") is True:
            blocked.append({"key": row["key"], "reason": "YouTube reports partner-claimed content"})
        if "licensedContent" not in details:
            blocked.append({"key": row["key"], "reason": "claim status unavailable"})
    report["api_preflight"] = "pass" if not blocked else "blocked"
    report["api_preflight_errors"] = blocked
    if blocked:
        report["status"] = "blocked"
        write_report(report)
        raise SystemExit(f"API preflight found {len(blocked)} issues; no licenses were changed.")

    rights_changed = 0
    progress_changed = 0
    # Reconcile any license update that succeeded remotely before a prior run
    # stopped on a field omitted from its final videos.list response.
    for row in candidates:
        remote_status = remote[row["video_id"]].get("status", {})
        if (remote_status.get("license") != TARGET_LICENSE
                or rights[row["key"]].get("youtube_license") == TARGET_LICENSE):
            continue
        key = row["key"]
        verified_at = datetime.now(timezone.utc).isoformat()
        rights[key]["youtube_license"] = TARGET_LICENSE
        rights[key]["youtube_license_decision"] = (
            "User requested Creative Commons publication; applied after rights and API readback checks."
        )
        state_path = WORK / "renders" / key / "upload.json"
        state = read_json(state_path, {})
        state["youtube_license"] = TARGET_LICENSE
        state["youtube_license_verified_at"] = verified_at
        progress.setdefault("tracks", {}).setdefault(key, {})["youtube_license"] = TARGET_LICENSE
        progress["tracks"][key]["youtube_license_verified_at"] = verified_at
        write_private(RIGHTS_PATH, rights)
        write_private(state_path, state)
        write_private(PROGRESS_PATH, progress)
        report["updated"].append({"key": key, "video_id": row["video_id"],
                                  "license": TARGET_LICENSE, "verified_at": verified_at,
                                  "method": "reconciled-remote-readback"})
        rights_changed += 1
        progress_changed += 1

    target = [row for row in candidates
              if remote[row["video_id"]].get("status", {}).get("license") != TARGET_LICENSE][:args.limit]
    report["target_count"] = len(target)
    report["target_preview"] = [
        {"key": row["key"], "video_id": row["video_id"],
         "old_license": remote[row["video_id"]].get("status", {}).get("license")}
        for row in target
    ]
    write_report(report)
    for row in target:
        item = remote[row["video_id"]]
        old_status = item["status"]
        desired = dict(rights[row["key"]])
        desired["youtube_license"] = TARGET_LICENSE
        update_error = None
        update_response = None
        try:
            update_response = update_video_privacy(session, row["video_id"], "public", desired)
        except (SystemExit, requests.RequestException) as exc:
            # Reconcile once after a failed/ambiguous write. Never retry the update blindly.
            update_error = str(exc)

        expected_made_for_kids = old_status.get("selfDeclaredMadeForKids", rights[row["key"]].get("made_for_kids"))
        expected_synthetic = old_status.get("containsSyntheticMedia", rights[row["key"]].get("synthetic_disclosure"))
        final = {}
        final_status = {}
        synthetic_evidence = "unverified"
        readback_errors = []
        verified = False
        for delay in (0, 2, 5, 10, 20, 30):
            if delay:
                time.sleep(delay)
            try:
                verify = api_json(session, "GET", "videos", "Verify migrated Creative Commons license",
                                  params={"part": "id,snippet,status,processingDetails,contentDetails", "id": row["video_id"]})
            except (SystemExit, requests.RequestException) as exc:
                readback_errors.append(str(exc))
                continue
            items = verify.get("items", [])
            final = items[0] if len(items) == 1 else {}
            final_status = final.get("status", {})
            if "containsSyntheticMedia" in final_status:
                synthetic_verified = final_status.get("containsSyntheticMedia") == expected_synthetic
                synthetic_evidence = "final-videos-list"
            elif update_response and "containsSyntheticMedia" in update_response.get("status", {}):
                synthetic_verified = update_response["status"].get("containsSyntheticMedia") == expected_synthetic
                synthetic_evidence = "videos-update-response"
            else:
                # The source upload record carries the disclosure when YouTube
                # omits the synthetic flag from both API responses.
                synthetic_verified = rights[row["key"]].get("synthetic_disclosure") is True
                synthetic_evidence = "original-upload-record-field-not-returned"
            verified = (
                final.get("snippet", {}).get("channelId") == CHANNEL
                and final_status.get("privacyStatus") == "public"
                and final_status.get("license") == TARGET_LICENSE
                and final_status.get("embeddable") == old_status.get("embeddable")
                and final_status.get("publicStatsViewable") == old_status.get("publicStatsViewable")
                and final_status.get("selfDeclaredMadeForKids") is expected_made_for_kids
                and synthetic_verified
            )
            if verified:
                break
        if not verified:
            report["status"] = "stopped-on-api-error" if update_error else "stopped-on-readback-mismatch"
            report["failed"].append({"key": row["key"], "video_id": row["video_id"],
                                     "update_error": update_error, "readback_errors": readback_errors,
                                     "observed_status": final_status,
                                     "synthetic_disclosure_evidence": synthetic_evidence})
            write_report(report)
            raise SystemExit(f"Readback mismatch for {row['key']}; local records remain unchanged.")

        key = row["key"]
        rights[key]["youtube_license"] = TARGET_LICENSE
        rights[key]["youtube_license_decision"] = (
            "User requested Creative Commons publication; applied after rights and API readback checks."
        )
        state_path = WORK / "renders" / key / "upload.json"
        state = read_json(state_path, {})
        state["youtube_license"] = TARGET_LICENSE
        state["youtube_license_verified_at"] = datetime.now(timezone.utc).isoformat()
        progress.setdefault("tracks", {}).setdefault(key, {})["youtube_license"] = TARGET_LICENSE
        progress["tracks"][key]["youtube_license_verified_at"] = state["youtube_license_verified_at"]
        write_private(RIGHTS_PATH, rights)
        write_private(state_path, state)
        write_private(PROGRESS_PATH, progress)
        report["updated"].append({"key": key, "video_id": row["video_id"], "license": TARGET_LICENSE,
                                  "verified_at": state["youtube_license_verified_at"],
                                  "update_error_reconciled": update_error is not None,
                                  "synthetic_disclosure_evidence": synthetic_evidence})
        report["status"] = "applying"
        write_report(report)
        rights_changed += 1
        progress_changed += 1

    remaining_standard = sum(
        remote[row["video_id"]].get("status", {}).get("license") != TARGET_LICENSE
        for row in candidates if row not in target
    )
    report["status"] = "complete" if remaining_standard == 0 else "batch-complete"
    report["rights_changed"] = rights_changed
    report["progress_rows_changed"] = progress_changed
    report["remaining_standard_after_batch"] = remaining_standard
    write_report(report)
    print(json.dumps({"status": report["status"], "updated": rights_changed,
                      "remaining_standard": len(candidates) - len([r for r in candidates if r["old_license"] == TARGET_LICENSE]) - rights_changed,
                      "report": str(MIGRATION_PATH)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
