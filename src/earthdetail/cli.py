"""Command-line interface for read-only geospatial QA and provenance tools."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from earthdetail.geojson import load_geojson, validate_geojson
from earthdetail.manifest import read_manifest, sha256_file, verify_source
from earthdetail.report import render_report


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="earthdetail", description="Read-only geospatial QA and provenance tools"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    validate = sub.add_parser("validate", help="Validate basic GeoJSON structure")
    validate.add_argument("file", type=Path)
    validate.add_argument("--report", type=Path, help="Optional Markdown report destination")

    digest = sub.add_parser("hash", help="Calculate a source file SHA-256 checksum")
    digest.add_argument("file", type=Path)

    manifest = sub.add_parser("manifest", help="Inspect or verify a dataset manifest")
    manifest_sub = manifest.add_subparsers(dest="manifest_command", required=True)
    show = manifest_sub.add_parser("show", help="Display manifest metadata as JSON")
    show.add_argument("manifest", type=Path)
    verify = manifest_sub.add_parser("verify", help="Verify a source file against its manifest")
    verify.add_argument("manifest", type=Path)
    verify.add_argument("source", type=Path)
    return parser


def main() -> int:
    parser = _parser()
    args = parser.parse_args()
    try:
        if args.command == "validate":
            payload = load_geojson(args.file)
            report = render_report(validate_geojson(payload), str(args.file))
            if args.report:
                args.report.parent.mkdir(parents=True, exist_ok=True)
                args.report.write_text(report, encoding="utf-8")
            print(report)
        elif args.command == "hash":
            print(sha256_file(args.file))
        elif args.manifest_command == "show":
            print(json.dumps(read_manifest(args.manifest).to_dict(), ensure_ascii=False, indent=2))
        elif args.manifest_command == "verify":
            manifest = read_manifest(args.manifest)
            verify_source(manifest, args.source)
            print(f"Verified: {args.source}")
            print(f"Dataset: {manifest.dataset_id}")
            print(f"SHA-256: {manifest.sha256}")
    except (OSError, ValueError) as exc:
        parser.exit(2, f"earthdetail: {exc}\\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
