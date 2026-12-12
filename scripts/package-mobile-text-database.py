#!/usr/bin/env python3
"""Package the shared canonical text JSON for the native offline reader."""
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / ".cache/mobile/offline-text-db"
DEFAULT_OUTPUT = ROOT / "apps/mobile/assets/offline/text-database.zip"
MAX_ARCHIVE_BYTES = 200 * 1024 * 1024


def package(source: Path, output: Path) -> dict[str, object]:
    manifest_path = source / "manifest.json"
    catalog_path = source / "catalog.json"
    search_path = source / "search-index.json"
    for required in (manifest_path, catalog_path, search_path):
        if not required.is_file():
            raise ValueError(f"Missing {required}; run npm run mobile:database first.")

    manifest = json.loads(manifest_path.read_text())
    catalog = json.loads(catalog_path.read_text())
    if manifest.get("format") != "kinh-tang-pali-mobile-text-database" or manifest.get("schemaVersion") != 1:
        raise ValueError("Unsupported mobile text database format.")
    if len(catalog.get("collections", [])) != 5 or catalog.get("documentCount") != manifest.get("documentCount"):
        raise ValueError("Mobile database catalog does not cover all five Nikāyas.")

    files = sorted(path for path in source.rglob("*") if path.is_file())
    if not files or any(path.suffix.lower() != ".json" for path in files):
        raise ValueError("The offline reader package must contain JSON files only.")
    text_files = [path for path in files if path.is_relative_to(source / "texts")]
    if len(text_files) != manifest.get("documentCount"):
        raise ValueError(f"Expected {manifest.get('documentCount')} text files, found {len(text_files)}.")

    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9, allowZip64=True) as archive:
        for path in files:
            name = path.relative_to(source).as_posix()
            info = zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)

    with zipfile.ZipFile(output) as archive:
        corrupt = archive.testzip()
        if corrupt:
            output.unlink(missing_ok=True)
            raise ValueError(f"Archive validation failed at {corrupt}.")
        if len(archive.namelist()) != len(files):
            output.unlink(missing_ok=True)
            raise ValueError("Archive file count does not match the generated database.")

    size = output.stat().st_size
    if size > MAX_ARCHIVE_BYTES:
        output.unlink(missing_ok=True)
        raise ValueError(f"JSON database archive is {size / 1024 / 1024:.1f} MiB; limit is 200 MiB.")
    return {**manifest, "archiveBytes": size, "files": len(files)}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    result = package(args.source.resolve(), args.output.resolve())
    print(
        f"offline JSON database: {result['documentCount']:,} texts, "
        f"{result['segmentCount']:,} segments, "
        f"{result['archiveBytes'] / 1024 / 1024:.1f} MiB packaged"
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        print(f"offline database package failed: {error}", file=sys.stderr)
        raise SystemExit(1)
