#!/usr/bin/env python3
"""Upload and register one approved 50-track English R2 batch.

This script never calls Gemini, deletes an object, overwrites an existing key, or
commits media. It uses only the Cloudflare REST API and the pinned public bucket.
"""
import argparse
import fcntl
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from audio_pipeline import digest, mp3_info, split_text  # noqa: E402

PROFILE_PATH = ROOT / "source/english-narration-profile.json"
GENERATION_AUTH_PATH = ROOT / "source/english-audio-generation-authorization.json"
RELEASE_APPROVAL_PATH = ROOT / "source/english-audio-approvals.json"
SOURCE_MAP_PATH = ROOT / "docs/audio-english-source-rights-map-20261127.json"
GENERATION_STATE_PATH = ROOT / "audio/english-generation-state.json"
STORAGE_PATH = ROOT / "source/audio-storage.json"
SOURCE_RESOLVER = ROOT / "scripts/audio-english-source.ts"
AUTHORIZATION_CHECK = ROOT / "scripts/audio-english-authorization-check.ts"
RELEASE_LOCK_PATH = Path("/private/tmp/kinh-tang-pali-english-r2-release.lock")
PART_MAX_SECONDS = 30 * 60
RELEASE_BATCH_SIZE = 50
R2_API_BASE = "https://api.cloudflare.com/client/v4"
R2_STANDARD_RATES = {
    "as_of": "2026-10-30",
    "storage_usd_per_gb_month": 0.015,
    "class_a_usd_per_million": 4.50,
    "class_b_usd_per_million": 0.36,
    "egress_usd": 0.0,
    "free_tier_applied": False,
    "estimate_basis": "gross incremental usage; account free-tier usage and listener traffic are unknown",
}


class ReleaseError(RuntimeError):
    pass


class CloudflareError(ReleaseError):
    def __init__(self, status, operation):
        self.status = status
        self.operation = operation
        super().__init__(f"Cloudflare {operation} failed with HTTP {status}; no automatic retry was made")


def now():
    return datetime.now(timezone.utc).isoformat()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json_atomic(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def compact_hash(value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return sha256_bytes(raw)


def source_map_identity(source_map):
    pairs = sorted([[row["uid"], row["source_sha256"]] for row in source_map["uid_source_map"]])
    uid_lines = [uid for uid, _ in pairs]
    return {
        "pairs": pairs,
        "uid_source_hash_map_sha256": compact_hash(pairs),
        "candidate_uid_set_sha256": sha256_bytes("\n".join(uid_lines).encode("utf-8")),
        "candidate_count": len(pairs),
    }


def assert_preflight(preflight_path, approval, source_map_sha, source_map):
    path = Path(preflight_path).resolve()
    if not path.is_file():
        raise ReleaseError("A fresh provider-free preflight report is required")
    preflight_bytes = path.read_bytes()
    preflight = json.loads(preflight_bytes)
    generated = datetime.fromisoformat(preflight.get("generated_at", "").replace("Z", "+00:00"))
    age_seconds = (datetime.now(timezone.utc) - generated.astimezone(timezone.utc)).total_seconds()
    if age_seconds < 0 or age_seconds > 2 * 60 * 60:
        raise ReleaseError("Preflight report must be no more than two hours old")
    if (preflight.get("source_commit") != approval.get("source_commit")
        or preflight.get("upstream_manifest_commit") != approval.get("source_commit")):
        raise ReleaseError("Preflight source commit differs from the approved English scope")
    if preflight.get("policy") != "resolved-english-column-v1" or preflight.get("provider_calls") != 0 or preflight.get("uploads") != 0:
        raise ReleaseError("Release requires a provider-free resolved-English preflight")
    totals = preflight.get("totals", {})
    if totals.get("partial") != 0 or totals.get("blocked") != 0:
        raise ReleaseError("Fresh preflight has partial or blocked English candidates")
    candidates = preflight.get("candidate_uids")
    if not isinstance(candidates, list) or len(candidates) != totals.get("candidates") or len(set(candidates)) != len(candidates):
        raise ReleaseError("Fresh preflight candidate UID list is malformed")
    identity = source_map_identity(source_map)
    if len(candidates) != identity["candidate_count"] or set(candidates) != {uid for uid, _ in identity["pairs"]}:
        raise ReleaseError("Fresh preflight UID set differs from the pinned source map")
    if approval.get("source_map_sha256") != source_map_sha:
        raise ReleaseError("Approved source-map file hash is stale")
    if approval.get("uid_source_hash_map_sha256") != identity["uid_source_hash_map_sha256"]:
        raise ReleaseError("Approved UID/source-hash map does not match the pinned map")
    if approval.get("candidate_uid_set_sha256") != identity["candidate_uid_set_sha256"]:
        raise ReleaseError("Approved candidate UID-set hash does not match the pinned map")
    return preflight, preflight_bytes


def verify_approval_scope(preflight_path, report_path):
    command = [
        "node", "--import", "tsx/esm", str(AUTHORIZATION_CHECK),
        "--preflight", str(Path(preflight_path).resolve()), "--output", str(Path(report_path).resolve()),
    ]
    env = os.environ.copy()
    env["TMPDIR"] = "/private/tmp"
    result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip().splitlines()[-1:] or ["authorization audit failed"]
        raise ReleaseError(f"English authorization audit failed: {detail[0]}")
    report = read_json(report_path)
    if (report.get("candidate_count") != report.get("authorized_count")
        or report.get("blocked_count") != 0
        or report.get("authorization_scope_issues")):
        raise ReleaseError("English authorization audit did not authorize the entire fresh candidate set")
    return report


def load_local_environment():
    env_path = Path(os.environ.get("NARRATION_ENV_FILE", "/Volumes/SSD/kinh-tang-pali/.env"))
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def cloudflare_token():
    load_local_environment()
    token = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
    if token:
        return token, "CLOUDFLARE_API_TOKEN"
    command = ["bunx", "--package", "wrangler@4.149.0", "wrangler", "auth", "token"]
    env = os.environ.copy()
    env["BUN_TMPDIR"] = "/private/tmp/english-audio-bun-tmp"
    env["BUN_INSTALL"] = "/private/tmp/english-audio-bun-install"
    env["TMPDIR"] = "/private/tmp/english-audio-bun-tmp"
    try:
        result = subprocess.run(command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, check=False, timeout=90)
    except (OSError, subprocess.TimeoutExpired):
        raise ReleaseError("Wrangler OAuth token unavailable; no R2 request was attempted") from None
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip() and line.strip().isascii() and not any(ch.isspace() for ch in line.strip())]
    if result.returncode != 0 or len(lines) != 1:
        raise ReleaseError("No Cloudflare token is available. Renew the existing Wrangler login, then resume this cached release; no upload was attempted.")
    return lines[0], "wrangler-oauth"


def api_json(token, account, bucket, path_suffix, operation):
    url = f"{R2_API_BASE}/accounts/{account}/r2/buckets/{urllib.parse.quote(bucket, safe='')}{path_suffix}"
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"}, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            payload = json.loads(response.read())
    except urllib.error.HTTPError as error:
        raise CloudflareError(error.code, operation) from None
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        raise ReleaseError(f"Cloudflare {operation} transport/response failed; inspect the bucket before resuming. No automatic retry was made.") from None
    if payload.get("success") is not True or not isinstance(payload.get("result"), dict):
        raise ReleaseError(f"Cloudflare {operation} returned an unsuccessful response")
    return payload["result"]


def validate_r2_destination(token, storage, distribution):
    account = storage.get("account_id")
    bucket = storage.get("bucket_name")
    if not account or not bucket or os.environ.get("CLOUDFLARE_ACCOUNT_ID", account) != account:
        raise ReleaseError("Authenticated Cloudflare account does not match the pinned audio storage account")
    if distribution.get("bucket") != bucket or distribution.get("public_base_url") != storage.get("public_base_url"):
        raise ReleaseError("English release destination differs from the pinned R2 storage record")
    info = api_json(token, account, bucket, "", "bucket verification")
    if info.get("id") and storage.get("bucket_id") and info["id"] != storage["bucket_id"]:
        raise ReleaseError("R2 bucket ID differs from the pinned storage record")
    domain = api_json(token, account, bucket, "/domains/managed", "managed public domain verification")
    if domain.get("enabled") is not True or not isinstance(domain.get("domain"), str):
        raise ReleaseError("The pinned R2 public domain is disabled or missing; this script will not enable it")
    public_base = "https://" + domain["domain"]
    if public_base != distribution.get("public_base_url"):
        raise ReleaseError("Managed R2 public domain differs from the editor-approved destination")
    return account, bucket, public_base


def public_read(url, byte_range=None):
    headers = {"User-Agent": "kinh-tang-pali-english-audio/1.0"}
    if byte_range is not None:
        headers["Range"] = byte_range
    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return 404, error.headers, b""
        raise CloudflareError(error.code, "public object verification") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ReleaseError("Public R2 read failed; no automatic retry was made. Resume only after checking the immutable key.") from None


def verify_public_object(url, expected_bytes, expected_sha256, initial_read=None):
    status, headers, body = initial_read if initial_read is not None else public_read(url)
    if status != 200:
        raise ReleaseError(f"Public R2 full read returned HTTP {status}")
    if headers.get_content_type() != "audio/mpeg":
        raise ReleaseError("Public R2 object is not served as audio/mpeg")
    if len(body) != expected_bytes or sha256_bytes(body) != expected_sha256:
        raise ReleaseError("Public R2 object hash or byte count does not match the local MP3")
    end = min(1023, expected_bytes - 1)
    range_status, range_headers, range_body = public_read(url, f"bytes=0-{end}")
    if range_status != 206 or range_body != body[:end + 1]:
        raise ReleaseError("Public R2 range readback failed")
    content_range = range_headers.get("Content-Range", "")
    if content_range and not content_range.startswith(f"bytes 0-{end}/"):
        raise ReleaseError("Public R2 range response has an unexpected Content-Range")
    return {"full_sha256_verified": True, "bytes_verified": True, "range_verified": True, "range_bytes": len(range_body)}


def object_key(source, profile_sha, object_sha, part_number=None):
    prefix = f"en/{source['collection']}/{source['uid']}/{source['source_sha256']}-{profile_sha}/"
    if part_number is None:
        filename = f"{object_sha}.mp3"
    else:
        filename = f"part-{part_number:03d}-{object_sha}.mp3"
    return prefix + filename


def check_ignored_media(path):
    relative = path.relative_to(ROOT).as_posix()
    result = subprocess.run(["git", "check-ignore", "--quiet", "--", relative], cwd=ROOT, check=False)
    if result.returncode != 0:
        raise ReleaseError(f"Generated media is not ignored by Git: {relative}")


def source_dependencies(row):
    dependencies = []
    if row.get("uses_sujato"):
        relative = row.get("sujato_source_path")
        expected = row.get("sujato_source_sha256")
        path = ROOT / ".cache/upstream/suttacentral" / relative
        if not relative or not path.is_file() or sha256_bytes(path.read_bytes()) != expected:
            raise ReleaseError(f"Pinned Sujato source dependency differs for {row['uid']}")
        dependencies.append({"path": relative, "sha256": expected})
    if row.get("uses_english_project"):
        for field, hash_field in (("project_content_path", "project_content_sha256"), ("project_review_meta_path", "english_project_meta_sha256")):
            relative = row.get(field)
            expected = row.get(hash_field)
            path = ROOT / relative if relative else None
            if not relative or not path or not path.is_file() or sha256_bytes(path.read_bytes()) != expected:
                raise ReleaseError(f"Published English project dependency differs for {row['uid']}: {field}")
            dependencies.append({"path": relative, "sha256": expected})
    return dependencies


def resolve_source(collection, uid):
    command = ["node", "--import", "tsx/esm", str(SOURCE_RESOLVER), "--collection", collection, "--uid", uid]
    env = os.environ.copy()
    env["TMPDIR"] = "/private/tmp"
    result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise ReleaseError(f"Current English resolver rejected {collection}/{uid}: {(result.stderr or result.stdout).strip().splitlines()[-1:]}")
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        raise ReleaseError(f"Current English resolver returned malformed data for {collection}/{uid}") from None


def find_track_manifest(collection, uid, expected_source_sha, profile_sha):
    pattern = ROOT / "audio/english" / collection / uid
    matches = []
    if pattern.exists():
        for path in pattern.glob("*/manifest.json"):
            try:
                item = read_json(path)
            except (OSError, json.JSONDecodeError):
                continue
            if (item.get("uid") == uid and item.get("collection") == collection
                and item.get("source_sha256") == expected_source_sha
                and item.get("profile_sha256") == profile_sha
                and item.get("source_commit") == read_json(GENERATION_AUTH_PATH)["scope"]["source_commit"]
                and item.get("track_kind") == "english-standard"):
                matches.append((path.parent, item))
    if len(matches) != 1:
        raise ReleaseError(f"Expected one exact cached English track for {collection}/{uid}; found {len(matches)}")
    return matches[0]


def sidecar_path(uid):
    collection, text_uid = uid.split("/", 1)
    return ROOT / "content/audio/en" / collection / f"{text_uid}.json"


def verify_existing_registration(uid, source_map_row, profile, profile_sha, approval):
    source_sha = source_map_row["source_sha256"]
    path = sidecar_path(uid)
    if not path.exists():
        return False
    existing = read_json(path)
    collection, text_uid = uid.split("/", 1)
    distribution = approval["approvals"]["public_distribution"]
    expected_refs = approved_refs(approval, {"source_segment_counts": {"english-sujato": source_map_row["english_sujato_segment_count"]}})
    dependencies = source_dependencies(source_map_row)
    if (existing.get("uid") != text_uid or existing.get("collection") != collection
        or existing.get("language") != "en" or existing.get("track_kind") != "english-translation"
        or existing.get("transcript_policy") != "resolved-english-column-v1"
        or existing.get("source_commit") != approval.get("source_commit")
        or existing.get("source_sha256") != source_sha
        or not isinstance(existing.get("transcript_sha256"), str) or len(existing["transcript_sha256"]) != 64
        or existing.get("narration_profile_id") != profile["id"]
        or existing.get("narration_profile_sha256") != profile_sha
        or existing.get("english_project_meta_sha256") != (source_map_row.get("english_project_meta_sha256") if source_map_row.get("uses_english_project") else None)
        or existing.get("source_dependencies") != dependencies
        or existing.get("approval_refs") != expected_refs
        or existing.get("r2_bucket") != distribution.get("bucket")
        or existing.get("review_status") not in {"pending", "approved"}
        or existing.get("upload_verified") is not True
        or existing.get("public_range_verified") is not True
        or existing.get("r2_full_sha256_verified") is not True):
        raise ReleaseError(f"Existing English sidecar is stale or conflicts with the pinned release: {uid}")
    approved = approval.get("authorized_uid_source_sha256", {}).get(uid)
    if approved != source_sha:
        raise ReleaseError(f"Existing English sidecar is outside the approved UID/source scope: {uid}")
    base = distribution["public_base_url"].rstrip("/")
    parts = existing.get("parts")
    if isinstance(parts, list):
        if len(parts) < 2 or existing.get("r2_key") is not None:
            raise ReleaseError(f"Existing English multipart registration is malformed: {uid}")
        expected_part_keys = []
        for index, part in enumerate(parts, 1):
            part_sha = part.get("sha256", "")
            if not isinstance(part_sha, str) or len(part_sha) != 64:
                raise ReleaseError(f"Existing English part checksum is malformed: {uid} part {index}")
            key = object_key({"collection": collection, "uid": text_uid, "source_sha256": source_sha}, profile_sha, part_sha, index)
            if (part.get("r2_key") != key or part.get("url") != f"{base}/{key}"
                or part.get("public_range_verified") is not True or part.get("r2_full_sha256_verified") is not True):
                raise ReleaseError(f"Existing English part key or verification is stale: {uid} part {index}")
            expected_part_keys.append(key)
        expected_sha = sha256_bytes("".join(part["sha256"] + "\n" for part in parts).encode("utf-8"))
        expected_bytes = sum(part.get("bytes", 0) for part in parts)
        expected_duration = sum(part.get("duration_seconds", 0) for part in parts)
        if (existing.get("sha256") != expected_sha or existing.get("bytes") != expected_bytes
            or not math.isclose(existing.get("duration_seconds", -1), expected_duration, abs_tol=0.001)
            or existing.get("url") != parts[0].get("url")
            or existing.get("asset_kind") != "reading-parts-v1"
            or existing.get("checksum_scope") != "ordered-part-sha256-lines"):
            raise ReleaseError(f"Existing English multipart checksum or duration is stale: {uid}")
    else:
        object_sha = existing.get("sha256", "")
        if not isinstance(object_sha, str) or len(object_sha) != 64:
            raise ReleaseError(f"Existing English single-object checksum is malformed: {uid}")
        key = object_key({"collection": collection, "uid": text_uid, "source_sha256": source_sha}, profile_sha, object_sha)
        if existing.get("r2_key") != key or existing.get("url") != f"{base}/{key}":
            raise ReleaseError(f"Existing English single-object key or URL is stale: {uid}")
    return True


def estimate_r2_cost(tracks, absent_object_count):
    total_bytes = sum(track["bytes"] for track in tracks)
    total_objects = sum(len(track["parts"]) for track in tracks)
    existing_objects = total_objects - absent_object_count
    class_a = absent_object_count
    class_b = absent_object_count * 3 + existing_objects * 2 + 2  # bucket and managed-domain checks
    storage_gb = total_bytes / 1_000_000_000
    storage_cost = storage_gb * R2_STANDARD_RATES["storage_usd_per_gb_month"]
    class_a_cost = class_a * R2_STANDARD_RATES["class_a_usd_per_million"] / 1_000_000
    class_b_cost = class_b * R2_STANDARD_RATES["class_b_usd_per_million"] / 1_000_000
    return {
        "pricing": R2_STANDARD_RATES,
        "objects": total_objects,
        "new_puts": absent_object_count,
        "estimated_class_b_reads": class_b,
        "gross_bytes": total_bytes,
        "gross_gigabytes_decimal": storage_gb,
        "gross_storage_for_one_full_month_usd": storage_cost,
        "gross_class_a_usd": class_a_cost,
        "gross_class_b_usd": class_b_cost,
        "estimated_first_month_gross_usd": storage_cost + class_a_cost + class_b_cost,
        "free_tier_discount_usd": None,
        "listener_traffic_included": False,
    }


def load_report(path):
    if not path.exists():
        return None
    return read_json(path)


def approved_refs(approval, source):
    approvals = approval["approvals"]
    return {
        "source_rights": approvals["source_rights"]["reference"] if source["source_segment_counts"]["english-sujato"] > 0 else None,
        "provider_use": approvals["provider_use"]["reference"],
        "cost_ceiling": approvals["cost_ceiling"]["reference"],
        "voice_sample": approvals["voice_sample"]["reference"],
        "public_distribution": approvals["public_distribution"]["reference"],
    }


def make_registration(track, profile, profile_sha, bucket, approval, batch_id):
    parts = track["parts"]
    shared = {
        "schema_version": 1,
        "uid": track["source"]["uid"],
        "collection": track["collection"],
        "language": "en",
        "track_kind": "english-translation",
        "transcript_policy": "resolved-english-column-v1",
        "source_commit": track["source"]["source_commit"],
        "source_sha256": track["source"]["source_sha256"],
        "transcript_sha256": track["source"]["transcript_sha256"],
        "segment_sources": [{"id": part["id"], "source": part["source"]} for part in track["source"]["segments"]],
        "source_dependencies": track["source_dependencies"],
        "english_project_meta_sha256": track["english_project_meta_sha256"],
        "narration_profile_id": profile["id"],
        "narration_profile_sha256": profile_sha,
        "r2_bucket": bucket,
        "approval_refs": approved_refs(approval, track["source"]),
        "upload_verified": True,
        "public_range_verified": True,
        "r2_full_sha256_verified": True,
        "review_status": "pending",
        "release_batch_id": batch_id,
        "duration_seconds": track["duration_seconds"],
        "scripture_start_seconds": 0,
        "sha256": track["sha256"],
        "bytes": track["bytes"],
    }
    if len(parts) == 1:
        shared["sha256"] = parts[0]["sha256"]
        shared["bytes"] = parts[0]["bytes"]
        shared["url"] = parts[0]["url"]
        shared["r2_key"] = parts[0]["r2_key"]
        return shared
    shared.update({
        "url": parts[0]["url"],
        "asset_kind": "reading-parts-v1",
        "checksum_scope": "ordered-part-sha256-lines",
        "parts": [{
            "part_number": part["part_number"],
            "url": part["url"],
            "r2_key": part["r2_key"],
            "sha256": part["sha256"],
            "bytes": part["bytes"],
            "duration_seconds": part["duration_seconds"],
            "public_range_verified": True,
            "r2_full_sha256_verified": True,
        } for part in parts],
    })
    return shared


def put_object(token, account, bucket, key, data):
    encoded_key = urllib.parse.quote(key, safe="/")
    url = f"{R2_API_BASE}/accounts/{account}/r2/buckets/{urllib.parse.quote(bucket, safe='')}/objects/{encoded_key}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "audio/mpeg",
        "Cache-Control": "public, max-age=31536000, immutable",
        "Content-Length": str(len(data)),
        "cf-r2-storage-class": "Standard",
    }
    request = urllib.request.Request(url, data=data, headers=headers, method="PUT")
    try:
        with urllib.request.urlopen(request, timeout=240) as response:
            body = response.read()
    except urllib.error.HTTPError as error:
        raise CloudflareError(error.code, "object upload") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ReleaseError("R2 upload transport failed. The write may have completed; resume only after checking the immutable public key.") from None
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        raise ReleaseError("R2 upload returned a malformed response; verify the immutable public key before resuming") from None
    if payload.get("success") is not True:
        raise ReleaseError("R2 rejected the object upload; inspect the immutable key before resuming")
    return payload.get("result", {})


def current_candidate_rows(preflight, source_map):
    mapping = {row["uid"]: row for row in source_map["uid_source_map"]}
    return [(uid, mapping[uid]) for uid in preflight["candidate_uids"]]


def registration_matches_batch(path, expected, batch_id):
    if not path.exists():
        return False
    actual = read_json(path)
    if actual.get("release_batch_id") != batch_id or actual != expected:
        raise ReleaseError(f"Existing sidecar conflicts with the resumable batch: {path.relative_to(ROOT)}")
    return True


def batch_document_path(prefix):
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return Path(prefix or f"/private/tmp/english-audio-r2-batch-{timestamp}.json").resolve()


def validate_completed_track(candidate, source_map_row, generation_state, profile, profile_sha, approval, storage):
    collection, uid = candidate.split("/", 1)
    if generation_state.get("completed_uids", {}).get(candidate) != source_map_row["source_sha256"]:
        raise ReleaseError(f"Generation checkpoint does not mark the current source complete: {candidate}")
    source = resolve_source(collection, uid)
    if source.get("source_sha256") != source_map_row["source_sha256"] or source.get("status") != "ready":
        raise ReleaseError(f"Current English source identity is not release-ready: {candidate}")
    directory, manifest = find_track_manifest(collection, uid, source["source_sha256"], profile_sha)
    if (manifest.get("source_sha256") != source["source_sha256"]
        or manifest.get("transcript_sha256") != source.get("transcript_sha256")
        or manifest.get("profile_id") != profile["id"]
        or manifest.get("profile_sha256") != profile_sha
        or manifest.get("review_status") != "pending"
        or manifest.get("public_upload") is not False
        or manifest.get("transcript_policy") != "resolved-english-column-v1"):
        raise ReleaseError(f"Local English manifest identity, review, or release state differs: {candidate}")
    segment_sources = [{"id": segment["id"], "source": segment["source"]} for segment in source.get("segments", [])]
    if manifest.get("source_segments") != segment_sources:
        raise ReleaseError(f"Cached segment order or per-segment English provenance differs: {candidate}")
    if manifest.get("source_segment_counts") != source.get("source_segment_counts"):
        raise ReleaseError(f"Cached English source layer counts differ: {candidate}")
    cached_source = read_json(directory / "source.json")
    cached_profile = read_json(directory / "profile.json")
    if cached_source != source or cached_profile != profile:
        raise ReleaseError(f"Cached English source/profile snapshot differs: {candidate}")
    transcript = "\n".join(segment["text"] for segment in source["segments"])
    planned_text = split_text(transcript, profile["chunk_max_chars"])
    planned = [{"index": index, "text": text, "text_sha256": digest(text.encode("utf-8"))}
               for index, text in enumerate(planned_text)]
    plan_path = directory / "plan.json"
    checkpoint_path = directory / "checkpoint.json"
    if not plan_path.is_file() or read_json(plan_path) != planned:
        raise ReleaseError(f"Cached TTS chunk plan differs from the current resolved English text: {candidate}")
    plan_sha = compact_hash(planned)
    fingerprint = compact_hash([source["source_sha256"], profile_sha, plan_sha])
    checkpoint = read_json(checkpoint_path) if checkpoint_path.is_file() else {}
    if (manifest.get("chunk_plan_sha256") != plan_sha
        or manifest.get("chunk_count") != len(planned)
        or checkpoint.get("fingerprint") != fingerprint
        or set(checkpoint.get("chunks", {})) != {str(index) for index in range(len(planned))}):
        raise ReleaseError(f"TTS checkpoint is incomplete or does not match the resolved English chunk plan: {candidate}")
    for index, item in enumerate(planned):
        saved = checkpoint["chunks"][str(index)]
        if (saved.get("index") != index or saved.get("text") != item["text"]
            or saved.get("text_sha256") != item["text_sha256"]):
            raise ReleaseError(f"TTS checkpoint chunk text differs from the current English source: {candidate} chunk {index}")
    dependencies = source_dependencies(source_map_row)
    project_meta_sha = source_map_row.get("english_project_meta_sha256") if source_map_row.get("uses_english_project") else None
    local_parts = manifest.get("parts")
    if not isinstance(local_parts, list) or not local_parts:
        raise ReleaseError(f"Cached English track has no MP3 parts: {candidate}")
    parts = []
    total_duration = 0.0
    total_bytes = 0
    for index, local_part in enumerate(local_parts, 1):
        if local_part.get("part_number") != index or local_part.get("file") != f"part-{index:03d}.mp3":
            raise ReleaseError(f"Cached part order or filename is invalid: {candidate}")
        duration = local_part.get("duration_seconds")
        if not isinstance(duration, (int, float)) or not 0 < duration <= PART_MAX_SECONDS:
            raise ReleaseError(f"English MP3 part exceeds the 30-minute limit: {candidate} part {index}")
        media_path = directory / local_part["file"]
        check_ignored_media(media_path)
        if not media_path.is_file():
            raise ReleaseError(f"Cached MP3 part is missing: {candidate} part {index}")
        data = media_path.read_bytes()
        measured = mp3_info(data)
        if (measured["sha256"] != local_part.get("sha256")
            or measured["bytes"] != local_part.get("bytes")
            or not math.isclose(measured["duration_seconds"], duration, abs_tol=0.001)):
            raise ReleaseError(f"Cached MP3 integrity check failed: {candidate} part {index}")
        if local_part.get("mp3_integrity") != measured:
            raise ReleaseError(f"Cached MP3 integrity metadata differs: {candidate} part {index}")
        part_number = index if len(local_parts) > 1 else None
        key = object_key(source, profile_sha, measured["sha256"], part_number)
        parts.append({
            "part_number": index,
            "file": media_path.relative_to(ROOT).as_posix(),
            "sha256": measured["sha256"],
            "bytes": measured["bytes"],
            "duration_seconds": measured["duration_seconds"],
            "r2_key": key,
            "url": storage["public_base_url"].rstrip("/") + "/" + key,
            "verified": False,
        })
        total_duration += measured["duration_seconds"]
        total_bytes += measured["bytes"]
    if not math.isclose(total_duration, manifest.get("duration_seconds", -1), abs_tol=0.001):
        raise ReleaseError(f"Cached part durations do not sum to the track duration: {candidate}")
    if not dependencies:
        raise ReleaseError(f"English track has no source dependencies: {candidate}")
    track_sha256 = parts[0]["sha256"] if len(parts) == 1 else sha256_bytes(
        "".join(part["sha256"] + "\n" for part in parts).encode("utf-8"),
    )
    return {
        "uid": candidate,
        "collection": collection,
        "source": source,
        "source_map_row": source_map_row,
        "source_dependencies": dependencies,
        "english_project_meta_sha256": project_meta_sha,
        "manifest_path": (directory / "manifest.json").relative_to(ROOT).as_posix(),
        "local_manifest": manifest,
        "parts": parts,
        "duration_seconds": total_duration,
        "bytes": total_bytes,
        "sha256": track_sha256,
    }


def run(args):
    approval = read_json(RELEASE_APPROVAL_PATH)
    generation_auth = read_json(GENERATION_AUTH_PATH)
    profile = read_json(PROFILE_PATH)
    storage = read_json(STORAGE_PATH)
    source_map_bytes = SOURCE_MAP_PATH.read_bytes()
    source_map = json.loads(source_map_bytes)
    source_map_sha = sha256_bytes(source_map_bytes)
    preflight, preflight_bytes = assert_preflight(args.preflight, approval, source_map_sha, source_map)
    profile_sha = compact_hash(profile)
    if (approval.get("schema_version") != 3 or approval.get("release_status") != "approved"
        or approval.get("profile") != {"status": "approved", "id": profile.get("id"), "sha256": profile_sha}
        or generation_auth.get("cost_ceiling", {}).get("max_usd") != 400
        or generation_auth.get("cost_ceiling", {}).get("includes_r2") is not False
        or profile_sha != approval.get("profile", {}).get("sha256")):
        raise ReleaseError("Pinned English release/profile/TTS-only cost approvals are not valid")
    distribution = approval.get("approvals", {}).get("public_distribution", {})
    r2_cost = distribution.get("r2_cost_approval", {})
    if (distribution.get("destination") != "r2-public" or distribution.get("key_prefix") != "en/"
        or r2_cost.get("status") != "approved" or r2_cost.get("separate_from_tts_cap") is not True
        or r2_cost.get("estimate_each_batch_before_upload") is not True):
        raise ReleaseError("Separate public R2 and per-batch cost approvals are required")
    state = read_json(GENERATION_STATE_PATH)
    if (state.get("source_commit") != approval.get("source_commit")
        or state.get("profile_sha256") != profile_sha
        or state.get("cost_cap_usd") != 400):
        raise ReleaseError("Local generation checkpoint differs from the approved source/profile/cap")

    auth_report_path = Path("/private/tmp") / f"english-audio-auth-{sha256_bytes(preflight_bytes)[:16]}.json"
    authorization_report = verify_approval_scope(args.preflight, auth_report_path)
    if authorization_report.get("preflight_sha256") != sha256_bytes(preflight_bytes):
        raise ReleaseError("English authorization report does not attest to this exact fresh preflight")

    candidate_rows = current_candidate_rows(preflight, source_map)
    map_by_uid = {row["uid"]: row for row in source_map["uid_source_map"]}
    completed = state.get("completed_uids", {})
    all_pending_completed = []
    registered_uids = []
    for uid, row in candidate_rows:
        if uid not in completed:
            continue
        if verify_existing_registration(uid, row, profile, profile_sha, approval):
            registered_uids.append(uid)
        else:
            all_pending_completed.append((uid, row))

    if args.final:
        if state.get("status") != "complete" or len(completed) != len(preflight["candidate_uids"]):
            raise ReleaseError("The final smaller batch requires complete local generation for every current candidate")
        if len(all_pending_completed) >= RELEASE_BATCH_SIZE:
            raise ReleaseError("Use a regular 50-track batch; --final is only for a remainder under 50")
    elif len(all_pending_completed) < RELEASE_BATCH_SIZE and not args.resume_report:
        for uid, row in all_pending_completed:
            validate_completed_track(uid, row, state, profile, profile_sha, approval, storage)
        report = {
            "schema_version": 1,
            "status": "waiting-for-50-completed-tracks",
            "generated_at": now(),
            "source_commit": approval["source_commit"],
            "source_map_sha256": source_map_sha,
            "profile_id": profile["id"],
            "profile_sha256": profile_sha,
            "candidate_count": len(preflight["candidate_uids"]),
            "completed_count": len(completed),
            "registered_count": len(registered_uids),
            "ready_unregistered_count": len(all_pending_completed),
            "locally_verified_count": len(all_pending_completed),
            "next_batch_required": RELEASE_BATCH_SIZE,
            "tts_cap_usd": 400,
            "r2_uploads": 0,
        }
        report_path = batch_document_path(args.report)
        if report_path.exists():
            raise ReleaseError(f"Refusing to overwrite an existing report: {report_path}")
        write_json_atomic(report_path, report)
        print(json.dumps({"status": report["status"], "completed": len(completed), "ready": len(all_pending_completed), "required": RELEASE_BATCH_SIZE, "report": str(report_path)}, indent=2))
        return 0

    if args.resume_report:
        report_path = Path(args.resume_report).resolve()
        report = read_json(report_path)
        if report.get("status") not in {"planned", "uploading", "upload-incomplete", "sidecar-writing", "sidecar-incomplete"}:
            raise ReleaseError("This report is not an incomplete resumable English R2 batch")
        batch_uids = report.get("uids")
        if not isinstance(batch_uids, list) or not batch_uids or len(batch_uids) > RELEASE_BATCH_SIZE:
            raise ReleaseError("Resumable report has an invalid UID list")
        selected = []
        ordered_pending = {uid: (uid, row) for uid, row in all_pending_completed}
        for uid in batch_uids:
            if uid not in ordered_pending:
                existing = sidecar_path(uid)
                if not existing.exists() or read_json(existing).get("release_batch_id") != report.get("batch_id"):
                    raise ReleaseError(f"Resumable batch UID is no longer complete and unregistered: {uid}")
                ordered_pending[uid] = (uid, map_by_uid[uid])
            selected.append((uid, ordered_pending[uid][1]))
        tracks = [validate_completed_track(uid, row, state, profile, profile_sha, approval, storage) for uid, row in selected]
        if [track["uid"] for track in tracks] != batch_uids:
            raise ReleaseError("Resumable batch order differs from the original batch plan")
        batch_id = report["batch_id"]
        if report.get("preflight_candidate_uid_set") != sorted(preflight["candidate_uids"]):
            raise ReleaseError("Resumable batch source candidate set changed; it requires a fresh release plan")
    else:
        count = min(RELEASE_BATCH_SIZE, len(all_pending_completed)) if args.final else RELEASE_BATCH_SIZE
        selected = all_pending_completed[:count]
        tracks = [validate_completed_track(uid, row, state, profile, profile_sha, approval, storage) for uid, row in selected]
        batch_seed = [[track["uid"], track["source"]["source_sha256"], track["sha256"], [part["sha256"] for part in track["parts"]]] for track in tracks]
        batch_hash = compact_hash(batch_seed)
        first = tracks[0]["uid"].replace("/", "-")
        last = tracks[-1]["uid"].replace("/", "-")
        batch_id = f"en-r2-{first}-to-{last}-{batch_hash[:12]}"
        report_path = batch_document_path(args.report)
        if report_path.exists():
            raise ReleaseError(f"Refusing to overwrite an existing report: {report_path}")
        report = {
            "schema_version": 1,
            "status": "planned",
            "batch_id": batch_id,
            "created_at": now(),
            "source_commit": approval["source_commit"],
            "source_map_sha256": source_map_sha,
            "preflight_sha256": sha256_bytes(preflight_bytes),
            "preflight_generated_at": preflight["generated_at"],
            "preflight_candidate_uid_set": sorted(preflight["candidate_uids"]),
            "profile_id": profile["id"],
            "profile_sha256": profile_sha,
            "r2_bucket": distribution["bucket"],
            "r2_public_base_url": distribution["public_base_url"],
            "r2_key_prefix": "en/",
            "tts_cap_usd": 400,
            "r2_cost_approval_reference": r2_cost["reference"],
            "batch_size": len(tracks),
            "final_remainder": bool(args.final),
            "uids": [track["uid"] for track in tracks],
            "authorization_report_path": str(auth_report_path),
            "authorization_report_sha256": sha256_bytes(Path(auth_report_path).read_bytes()),
            "tracks": tracks,
            "objects": [],
            "r2_cost_estimate": None,
            "r2_uploads": 0,
            "registered_uids": [],
            "review_status": "pending",
        }

    if args.plan_only:
        if report.get("status") == "planned":
            count_objects = sum(len(track["parts"]) for track in tracks)
            report["r2_cost_estimate"] = estimate_r2_cost(tracks, count_objects)
            report["r2_cost_estimate"]["estimate_scope"] = "worst case: every planned object is a new R2 write"
            report["status"] = "plan-only"
            report["planned_at"] = now()
            write_json_atomic(report_path, report)
        print(json.dumps({
            "status": report.get("status"), "batch_id": report.get("batch_id"),
            "batch_size": len(tracks), "uids": [track["uid"] for track in tracks],
            "r2_cost_estimate": report.get("r2_cost_estimate"), "report": str(report_path),
            "provider_calls": 0, "r2_uploads": 0,
        }, indent=2))
        return 0

    if not args.release and not args.resume_report:
        raise ReleaseError("Choose --plan-only or --release")
    if args.resume_report and report.get("status") == "plan-only":
        raise ReleaseError("A plan-only report is not an upload authorization; create a fresh --release batch report")
    if len(tracks) == 0:
        raise ReleaseError("There are no tracks to upload in this batch")
    if not args.final and not args.resume_report and len(tracks) != RELEASE_BATCH_SIZE:
        raise ReleaseError("A normal release batch must contain exactly 50 completed UID tracks")
    if args.final and len(tracks) >= RELEASE_BATCH_SIZE:
        raise ReleaseError("The final release batch must be smaller than 50 tracks")

    with RELEASE_LOCK_PATH.open("a+") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        if report.get("status") in {"registered", "complete"}:
            raise ReleaseError("This English R2 batch is already registered")
        token, token_source = cloudflare_token()
        account, bucket, public_base = validate_r2_destination(token, storage, distribution)
        report["cloudflare_token_source"] = token_source
        report["r2_account_id"] = account
        report["r2_bucket"] = bucket
        report["r2_public_base_url"] = public_base
        report["status"] = "checking-existing-keys"
        report["updated_at"] = now()
        write_json_atomic(report_path, report)

        object_statuses = {item["r2_key"]: item for item in report.get("objects", [])}
        needs_upload = []
        missing_count = 0
        for track in tracks:
            for part in track["parts"]:
                url = public_base.rstrip("/") + "/" + part["r2_key"]
                status, headers, existing = public_read(url)
                expected_sha = part["sha256"]
                expected_bytes = part["bytes"]
                if status == 200:
                    if headers.get_content_type() != "audio/mpeg" or len(existing) != expected_bytes or sha256_bytes(existing) != expected_sha:
                        raise ReleaseError(f"An object already occupies the immutable key with different content: {part['r2_key']}")
                    verified = verify_public_object(url, expected_bytes, expected_sha, (status, headers, existing))
                    previous = object_statuses.get(part["r2_key"], {})
                    previously_uploaded = previous.get("status") == "uploaded-and-verified"
                    item_status = "uploaded-and-verified" if previously_uploaded else "verified-existing"
                    reused = not previously_uploaded
                elif status == 404:
                    missing_count += 1
                    verified = None
                    reused = False
                    item_status = "not-uploaded"
                else:
                    raise ReleaseError(f"Public R2 key preflight returned HTTP {status}: {part['r2_key']}")
                item = {
                    "uid": track["uid"], "part_number": part["part_number"],
                    "r2_key": part["r2_key"], "url": url,
                    "sha256": expected_sha, "bytes": expected_bytes,
                    "duration_seconds": part["duration_seconds"],
                    "status": item_status,
                    "reused_existing_exact_object": reused,
                    "verification": verified,
                }
                object_statuses[part["r2_key"]] = item
                if status == 404:
                    needs_upload.append((track, part, url, item))
                report["objects"] = list(object_statuses.values())
                report["updated_at"] = now()
                write_json_atomic(report_path, report)
                part["verified"] = True

        report["r2_cost_estimate"] = estimate_r2_cost(tracks, missing_count)
        report["r2_cost_estimate"]["estimate_scope"] = "gross incremental storage for one full month plus this batch's verified upload/readback operations; free-tier balance and later listener reads are unknown"
        report["status"] = "uploading"
        report["cost_estimate_recorded_at"] = now()
        report["updated_at"] = now()
        write_json_atomic(report_path, report)
        print(json.dumps({"batch_id": batch_id, "r2_cost_estimate": report["r2_cost_estimate"], "status": "R2 preflight complete; uploads starting"}, indent=2))

        for track, part, url, item in needs_upload:
            local_path = ROOT / part["file"]
            data = local_path.read_bytes()
            if len(data) != part["bytes"] or sha256_bytes(data) != part["sha256"]:
                raise ReleaseError(f"Local MP3 changed after planning: {part['file']}")
            if len(data) > 300_000_000:
                raise ReleaseError(f"MP3 part exceeds Cloudflare REST upload limit: {part['file']}")
            put_object(token, account, bucket, part["r2_key"], data)
            verification = verify_public_object(url, part["bytes"], part["sha256"])
            item["status"] = "uploaded-and-verified"
            item["verification"] = verification
            item["reused_existing_exact_object"] = False
            report["r2_uploads"] += 1
            report["objects"] = list(object_statuses.values())
            report["updated_at"] = now()
            write_json_atomic(report_path, report)

        if (len(report["objects"]) != sum(len(track["parts"]) for track in tracks)
            or any(item.get("status") not in {"uploaded-and-verified", "verified-existing"} for item in report["objects"])):
            raise ReleaseError("Not every object in this batch passed public full-hash, byte, and range verification")

        report["status"] = "sidecar-writing"
        report["verified_at"] = now()
        write_json_atomic(report_path, report)
        for track in tracks:
            registration = make_registration(track, profile, profile_sha, bucket, approval, batch_id)
            target = sidecar_path(track["uid"])
            target.parent.mkdir(parents=True, exist_ok=True)
            if registration_matches_batch(target, registration, batch_id):
                if track["uid"] not in report["registered_uids"]:
                    report["registered_uids"].append(track["uid"])
                    write_json_atomic(report_path, report)
                continue
            if target.exists():
                raise ReleaseError(f"Refusing to overwrite an existing English sidecar: {target.relative_to(ROOT)}")
            tmp = target.with_name(target.name + f".{os.getpid()}.tmp")
            tmp.write_text(json.dumps(registration, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            os.replace(tmp, target)
            report["registered_uids"].append(track["uid"])
            report["updated_at"] = now()
            write_json_atomic(report_path, report)

        report["status"] = "registered"
        report["registered_at"] = now()
        report["review_status"] = "pending"
        report["media_committed_to_git"] = False
        write_json_atomic(report_path, report)
    print(json.dumps({
        "status": report["status"], "batch_id": batch_id,
        "tracks_registered": len(report["registered_uids"]),
        "r2_objects_verified": len(report["objects"]), "r2_uploads": report["r2_uploads"],
        "r2_cost_estimate": report["r2_cost_estimate"], "report": str(report_path),
        "human_spoken_content_review": "pending", "media_committed_to_git": False,
    }, indent=2))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight", required=True, help="Fresh provider-free five-Nikāya preflight JSON")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan-only", action="store_true", help="Validate local ready tracks and costs; no R2 writes")
    mode.add_argument("--release", action="store_true", help="Upload and register one approved batch")
    parser.add_argument("--final", action="store_true", help="Allow the final remainder under 50 only after all candidates are generated")
    parser.add_argument("--report", help="New report path outside the repository; defaults to /private/tmp")
    parser.add_argument("--resume-report", help="Resume a previously incomplete, exact-head R2 batch report")
    args = parser.parse_args()
    if args.resume_report and not args.release:
        parser.error("--resume-report requires --release")
    if args.resume_report and (args.plan_only or args.final or args.report):
        parser.error("--resume-report cannot be combined with --plan-only, --final, or --report")
    if args.final and not args.release:
        parser.error("--final requires --release")
    if args.report:
        report_path = Path(args.report).resolve()
        if ROOT in report_path.parents or report_path == ROOT:
            parser.error("Release reports must stay outside the repository")
    try:
        return run(args)
    except (ReleaseError, CloudflareError) as error:
        print(f"BLOCKED: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
