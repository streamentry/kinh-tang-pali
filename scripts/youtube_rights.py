#!/usr/bin/env python3
"""Resolve YouTube narration rights from exact pinned source metadata."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCK_PATH = ROOT / "source/suttacentral.lock.json"


def _lock():
    return json.loads(LOCK_PATH.read_text())


def source_basis(track):
    kinds = track.get("sourceKinds", [])
    if track.get("language") == "en":
        third_party = []
        project = []
        if "english-sujato" in kinds:
            lock = _lock()
            edition = next((row for row in lock["referenceEditions"]
                            if row.get("path") == "translation/en/sujato"), None)
            if edition is None:
                raise SystemExit("Pinned Sujato license record is missing.")
            license_record = edition["license"]
            third_party.append({
                "layer": "english-sujato",
                "holder": license_record["holder"],
                "license": license_record["spdx"],
                "statement_from": license_record["statementFrom"],
                "statement_blob_sha": license_record.get("statementBlobSha"),
                "source_commit": lock["commit"],
                "basis": license_record["basis"],
                "attribution_required": license_record["attributionRequired"],
                "source_request": license_record.get("sourceRequest"),
            })
        if "english-project" in kinds:
            project.append({"layer": "english-project", "license": "CC0-1.0"})
        return {"source_kinds": kinds, "third_party": third_party, "project": project}
    return {"source_kinds": kinds, "project": [{"layer": "vietnamese-project", "license": "CC0-1.0"}]}


def text_rights_hold_reason(track):
    lock = _lock()
    sujato = next((row for row in lock["referenceEditions"]
                   if row.get("path") == "translation/en/sujato"), None)
    if sujato is None:
        return "YouTube redistribution is on hold: pinned Sujato license record is missing."
    license_record = sujato["license"]
    unsupported = []
    for item in source_basis(track).get("third_party", []):
        if (item.get("layer") != "english-sujato"
                or item.get("license") != license_record.get("spdx")
                or license_record.get("spdx") != "CC0-1.0"
                or item.get("source_commit") != lock.get("commit")
                or item.get("statement_from") != license_record.get("statementFrom")
                or item.get("statement_blob_sha") != license_record.get("statementBlobSha")
                or not isinstance(item.get("statement_blob_sha"), str)
                or len(item.get("statement_blob_sha", "")) != 40
                or "all translations created in Bilara and supported by SuttaCentral" not in item.get("basis", "")):
            unsupported.append(item)
    if not unsupported:
        return None
    layers = ", ".join(item.get("layer", "unknown source") for item in unsupported)
    terms = ", ".join(item.get("license") or "NOASSERTION" for item in unsupported)
    return f"YouTube redistribution is on hold: pinned CC0 evidence is missing for {layers} ({terms})."
