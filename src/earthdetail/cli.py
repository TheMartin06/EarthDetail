"""Command-line interface."""

from __future__ import annotations

import argparse
from pathlib import Path

from earthdetail.geojson import load_geojson, validate_geojson
from earthdetail.report import render_report


def main() -> int:
    parser = argparse.ArgumentParser(prog="earthdetail", description="Read-only geospatial QA tools")
    sub = parser.add_subparsers(dest="command", required=True)
    validate = sub.add_parser("validate", help="Validate basic GeoJSON structure")
    validate.add_argument("file", type=Path)
    validate.add_argument("--report", type=Path, help="Optional Markdown report destination")
    args = parser.parse_args()
    try:
        payload = load_geojson(args.file)
        report = render_report(validate_geojson(payload), str(args.file))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"earthdetail: {exc}\n")
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(report, encoding="utf-8")
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
