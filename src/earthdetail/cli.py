"""Command-line interface for read-only geospatial QA and provenance tools."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from earthdetail.geojson import load_geojson, validate_geojson
from earthdetail.compare import compare_geojson
from earthdetail.comparison_report import render_comparison_report
from earthdetail.manifest import read_manifest, sha256_file, verify_source
from earthdetail.osm import DEFAULT_ENDPOINT, discover_osm
from earthdetail.report import render_report
from earthdetail.review import ReviewQueue
from earthdetail.zones import ZoneRecord, ZoneRegistry
from earthdetail.area import BoundingBox
from earthdetail.overture import discover_latest_release, download_overture
from earthdetail.overture_export import export_overture_geojson
from earthdetail.catastro import inspect_catastro_wfs
from earthdetail.catastro_download import download_catastro_gml
from earthdetail.catastro_export import export_catastro_geojson
from earthdetail.mtn_grid import discover_mtn25_sheets
from earthdetail.pnoa_records import inspect_pnoa_record


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="earthdetail", description="Read-only geospatial QA and provenance tools"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    validate = sub.add_parser("validate", help="Validate basic GeoJSON structure")
    validate.add_argument("file", type=Path)
    validate.add_argument("--report", type=Path, help="Optional Markdown report destination")

    compare = sub.add_parser("compare", help="Compare two WGS84 GeoJSON FeatureCollections")
    compare.add_argument("left", type=Path)
    compare.add_argument("right", type=Path)
    compare.add_argument("--threshold", type=float, default=0.5,
                         help="Minimum bounding-box overlap ratio for polygon candidates (default: 0.5)")
    compare.add_argument("--max-distance-m", type=float, default=12.0,
                         help="Maximum approximate envelope separation for line/point candidates (default: 12 m)")
    compare.add_argument("--format", choices=("json", "markdown"), default="json",
                         help="Report format for stdout and --report (default: json)")
    compare.add_argument("--report", type=Path, help="Optional report destination")

    digest = sub.add_parser("hash", help="Calculate a source file SHA-256 checksum")
    digest.add_argument("file", type=Path)

    manifest = sub.add_parser("manifest", help="Inspect or verify a dataset manifest")
    manifest_sub = manifest.add_subparsers(dest="manifest_command", required=True)
    show = manifest_sub.add_parser("show", help="Display manifest metadata as JSON")
    show.add_argument("manifest", type=Path)
    verify = manifest_sub.add_parser("verify", help="Verify a source file against its manifest")
    verify.add_argument("manifest", type=Path)
    verify.add_argument("source", type=Path)

    zones = sub.add_parser("zones", help="Manage the cumulative local project zone registry")
    zones.add_argument("--registry", type=Path, required=True, help="Path to zones.json")
    zone_sub = zones.add_subparsers(dest="zones_command", required=True)
    zone_sub.add_parser("list", help="List all registered zones as JSON")
    add = zone_sub.add_parser("add", help="Add or update one zone without deleting others")
    add.add_argument("zone_id")
    add.add_argument("name")
    add.add_argument("west", type=float)
    add.add_argument("south", type=float)
    add.add_argument("east", type=float)
    add.add_argument("north", type=float)
    add.add_argument("--status", choices=("planned", "acquired", "analysed", "reviewed", "exported"),
                     default="planned")
    add.add_argument("--notes", default="")

    osm = sub.add_parser("osm", help="Read-only OpenStreetMap discovery")
    osm_sub = osm.add_subparsers(dest="osm_command", required=True)
    inspect = osm_sub.add_parser("inspect", help="Summarise OSM features inside a small bbox")
    inspect.add_argument("west", type=float)
    inspect.add_argument("south", type=float)
    inspect.add_argument("east", type=float)
    inspect.add_argument("north", type=float)
    inspect.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    inspect.add_argument("--timeout", type=int, default=45)
    overture = sub.add_parser("overture", help="Discover and acquire Overture Maps data")
    overture_sub = overture.add_subparsers(dest="overture_command", required=True)
    overture_sub.add_parser("latest", help="Show the latest official Overture release from STAC")
    overture_download = overture_sub.add_parser("download", help="Acquire one feature type for a bounded AOI")
    overture_download.add_argument("feature_type")
    overture_download.add_argument("--registry", type=Path, required=True,
                                   help="Path to the project's zones.json registry")
    overture_download.add_argument("--zone", required=True, help="Existing project zone identifier")
    overture_download.add_argument("--output", type=Path, required=True,
                                   help="New .parquet destination; existing files are never overwritten")
    overture_export = overture_sub.add_parser("export-geojson", help="Create a map-ready derivative from a raw GeoParquet extract")
    overture_export.add_argument("source", type=Path, help="Existing raw .parquet acquisition")
    overture_export.add_argument("--output", type=Path, required=True,
                                 help="New .geojson destination in processed data; never overwrites")

    pnoa = sub.add_parser("pnoa", help="Discover PNOA products and MTN25 coverage")
    pnoa_sub = pnoa.add_subparsers(dest="pnoa_command", required=True)
    pnoa_record = pnoa_sub.add_parser(
        "inspect-record", help="Inspect metadata for one official CNIG PNOA file record"
    )
    pnoa_record.add_argument("--record-id", type=int, required=True, help="CNIG detailArchivo sec identifier")
    pnoa_record.add_argument("--timeout", type=int, default=20)

    pnoa_sheets = pnoa_sub.add_parser(
        "sheets", help="Intersect the official CNIG MTN25 grid with a saved project zone"
    )
    pnoa_sheets.add_argument("--registry", type=Path, required=True, help="Path to zones.json")
    pnoa_sheets.add_argument("--zone", required=True, help="Existing project zone identifier")
    pnoa_sheets.add_argument("--grid", type=Path, required=True, help="Official CNIG CUADRICULAS.ZIP or extracted .shp")
    pnoa_sheets.add_argument("--layer", help="Exact current MTN25 shapefile member when archive has multiple layers")
    pnoa_sheets.add_argument("--output", type=Path, required=True, help="New GeoJSON output; never overwrites")

    catastro = sub.add_parser("catastro", help="Inspect official Catastro INSPIRE WFS metadata")
    catastro_sub = catastro.add_subparsers(dest="catastro_command", required=True)
    catastro_inspect = catastro_sub.add_parser("inspect", help="Read GetCapabilities for one INSPIRE theme")
    catastro_inspect.add_argument("theme", choices=("parcels", "buildings", "addresses"))
    catastro_inspect.add_argument("--timeout", type=int, default=25)
    catastro_download = catastro_sub.add_parser("download", help="Acquire bounded raw INSPIRE GML for a saved project zone")
    catastro_download.add_argument("theme", choices=("parcels", "buildings", "addresses"))
    catastro_download.add_argument("--registry", type=Path, required=True, help="Path to the project's zones.json registry")
    catastro_download.add_argument("--zone", required=True, help="Existing project zone identifier")
    catastro_download.add_argument("--output", type=Path, required=True, help="New .gml destination; existing files are never overwritten")
    catastro_download.add_argument("--epsg", type=int, choices=(25829, 25830, 25831), help="ETRS89 / UTM zone; inferred from the zone longitude when omitted")
    catastro_download.add_argument("--timeout", type=int, default=45)
    catastro_export = catastro_sub.add_parser("export-geojson", help="Create a map-ready layer from verified raw Catastro GML")
    catastro_export.add_argument("source", type=Path, help="Existing raw GML with its acquisition manifest")
    catastro_export.add_argument("--output", type=Path, required=True, help="New .geojson destination; never overwrites")

    reconcile = sub.add_parser("reconcile", help="Group GeoJSON records by explicitly mapped identifiers")
    reconcile_sub = reconcile.add_subparsers(dest="reconcile_command", required=True)
    reconcile_run = reconcile_sub.add_parser("run", help="Compare two sources using a shared, explicitly configured identifier namespace")
    reconcile_run.add_argument("left", type=Path)
    reconcile_run.add_argument("right", type=Path)
    reconcile_run.add_argument("--left-name", required=True)
    reconcile_run.add_argument("--right-name", required=True)
    reconcile_run.add_argument("--left-id-property", required=True)
    reconcile_run.add_argument("--right-id-property", required=True)
    reconcile_run.add_argument("--namespace", required=True,
                               help="Explicit identifier namespace shared by both mappings; never guessed")

    inventory = sub.add_parser("inventory", help="Build a read-only local dataset inventory for a saved project zone")
    inventory.add_argument("--registry", type=Path, required=True, help="Path to zones.json")
    inventory.add_argument("--zone", required=True, help="Existing project zone identifier")
    inventory.add_argument("--data-dir", type=Path, required=True, help="Project data directory to scan")
    inventory.add_argument("--output", type=Path, help="Optional new JSON report destination; never overwrites")

    review = sub.add_parser("review", help="Manage local human review of candidate features")
    review.add_argument("--queue", type=Path, required=True, help="Path to review-queue.json")
    review_sub = review.add_subparsers(dest="review_command", required=True)
    review_import = review_sub.add_parser("import", help="Import GeoJSON features as proposed candidates")
    review_import.add_argument("file", type=Path)
    review_import.add_argument("--zone", required=True)
    review_import.add_argument("--source", required=True)
    review_sub.add_parser("list", help="List candidates as JSON")
    decide = review_sub.add_parser("decide", help="Accept or reject one proposed candidate")
    decide.add_argument("candidate_id")
    decide.add_argument("decision", choices=("accepted", "rejected"))
    decide.add_argument("--note", default="")
    export = review_sub.add_parser("export", help="Export accepted candidates to GeoJSON")
    export.add_argument("destination", type=Path)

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
        elif args.command == "compare":
            result = compare_geojson(
                load_geojson(args.left), load_geojson(args.right), threshold=args.threshold,
                max_distance_m=args.max_distance_m
            )
            if args.format == "markdown":
                output = render_comparison_report(result, args.left.name, args.right.name)
            else:
                output = json.dumps(result.to_dict(), ensure_ascii=False, indent=2)
            if args.report:
                args.report.parent.mkdir(parents=True, exist_ok=True)
                args.report.write_text(output + ("" if output.endswith("\n") else "\n"), encoding="utf-8")
            print(output, end="" if output.endswith("\n") else "\n")
        elif args.command == "reconcile" and args.reconcile_command == "run":
            from earthdetail.reconcile import read_identifier_features, reconcile_by_identifier
            left_features = read_identifier_features(
                args.left, source_name=args.left_name,
                identifier_property=args.left_id_property,
                identifier_namespace=args.namespace,
            )
            right_features = read_identifier_features(
                args.right, source_name=args.right_name,
                identifier_property=args.right_id_property,
                identifier_namespace=args.namespace,
            )
            groups = reconcile_by_identifier((left_features, right_features))
            output = {
                "method": "explicit_identifier_only",
                "namespace": args.namespace,
                "left_source": args.left_name,
                "right_source": args.right_name,
                "left_records_with_identifier": len(left_features),
                "right_records_with_identifier": len(right_features),
                "matched_groups": [
                    {
                        "identifier": group.identifier_value,
                        "members": [
                            {
                                "source": member.source_name,
                                "feature_id": member.feature_id,
                                "geometry_type": member.geometry_type,
                                "source_path": member.source_path,
                                "properties": member.properties,
                                "manifest": member.manifest,
                            }
                            for member in group.members
                        ],
                    }
                    for group in groups
                ],
                "limitations": [
                    "Only explicitly mapped identifiers are matched.",
                    "No geometry-based or semantic equivalence is inferred.",
                    "Attributes and source geometries are not merged or modified.",
                    "The namespace mapping must be justified by the operator.",
                ],
            }
            print(json.dumps(output, ensure_ascii=False, indent=2))
        elif args.command == "hash":
            print(sha256_file(args.file))
        elif args.command == "manifest" and args.manifest_command == "show":
            print(json.dumps(read_manifest(args.manifest).to_dict(), ensure_ascii=False, indent=2))
        elif args.command == "manifest" and args.manifest_command == "verify":
            manifest = read_manifest(args.manifest)
            verify_source(manifest, args.source)
            print(f"Verified: {args.source}")
            print(f"Dataset: {manifest.dataset_id}")
            print(f"SHA-256: {manifest.sha256}")
        elif args.command == "zones":
            registry = ZoneRegistry(args.registry)
            if args.zones_command == "list":
                print(json.dumps(
                    [{"zone_id": z.zone_id, "name": z.name, "bounds": list(z.bounds),
                      "status": z.status, "notes": z.notes, "updated_at": z.updated_at}
                     for z in registry.list()], ensure_ascii=False, indent=2))
            elif args.zones_command == "add":
                registry.upsert(ZoneRecord(
                    args.zone_id, args.name,
                    (args.west, args.south, args.east, args.north),
                    args.status, args.notes,
                ))
                print(f"Saved zone: {args.zone_id}")
                print(f"Registry: {args.registry}")
        elif args.command == "overture" and args.overture_command == "latest":
            release = discover_latest_release()
            print(json.dumps({
                "provider": "Overture Maps Foundation",
                "release": release.release_id,
                "catalog": release.catalog_url,
                "capability": "discovered",
            }, ensure_ascii=False, indent=2))
        elif args.command == "overture" and args.overture_command == "download":
            registry = ZoneRegistry(args.registry)
            zone = next((item for item in registry.list() if item.zone_id == args.zone), None)
            if zone is None:
                raise ValueError(f"Unknown project zone: {args.zone}")
            bounds = BoundingBox(*zone.bounds)
            result = download_overture(
                args.feature_type, bounds, args.output, zone_id=zone.zone_id
            )
            print(json.dumps({
                "data": str(result.data_path),
                "manifest": str(result.manifest_path),
                "release": result.release_id,
                "feature_type": result.feature_type,
                "size_bytes": result.size_bytes,
                "sha256": result.sha256,
            }, ensure_ascii=False, indent=2))
        elif args.command == "overture" and args.overture_command == "export-geojson":
            output, manifest, count, digest = export_overture_geojson(args.source, args.output)
            print(json.dumps({
                "source": str(args.source),
                "derived_layer": str(output),
                "manifest": str(manifest),
                "features": count,
                "sha256": digest,
                "raw_source_preserved": True,
            }, ensure_ascii=False, indent=2))
        elif args.command == "pnoa" and args.pnoa_command == "inspect-record":
            record = inspect_pnoa_record(args.record_id, timeout=args.timeout)
            print(json.dumps({
                "provider": "Centro Nacional de Información Geográfica (CNIG)",
                "record_id": record.record_id,
                "product": record.product,
                "filename": record.filename,
                "published_date": record.published_date,
                "scale": record.scale,
                "size_mb": record.size_mb,
                "format": record.format,
                "reference_system": record.reference_system,
                "download_unit": record.download_unit,
                "detail_url": record.detail_url,
                "direct_download_url": record.direct_download_url,
                "capability": "metadata_discovered",
            }, ensure_ascii=False, indent=2))
        elif args.command == "pnoa" and args.pnoa_command == "sheets":
            registry = ZoneRegistry(args.registry)
            zone = next((item for item in registry.list() if item.zone_id == args.zone), None)
            if zone is None:
                raise ValueError(f"Unknown project zone: {args.zone}")
            result = discover_mtn25_sheets(
                args.grid, BoundingBox(*zone.bounds), args.output, layer=args.layer,
            )
            print(json.dumps({
                "provider": "Centro Nacional de Información Geográfica (CNIG)",
                "zone": zone.zone_id,
                "grid_source": str(result.source),
                "intersecting_sheets": [
                    {
                        "source_layer": sheet.source_layer,
                        "properties": sheet.properties,
                        "bounds": list(sheet.bounds),
                    }
                    for sheet in result.sheets
                ],
                "count": len(result.sheets),
                "geojson": str(result.output),
                "manifest": str(result.manifest),
                "sha256": result.sha256,
                "source_preserved": True,
                "download_links_resolved": False,
            }, ensure_ascii=False, indent=2))
        elif args.command == "catastro" and args.catastro_command == "download":
            registry = ZoneRegistry(args.registry)
            zone = next((item for item in registry.list() if item.zone_id == args.zone), None)
            if zone is None:
                raise ValueError(f"Unknown project zone: {args.zone}")
            bounds = BoundingBox(*zone.bounds)
            epsg = args.epsg
            if epsg is None:
                longitude = (bounds.west + bounds.east) / 2
                utm_zone = int((longitude + 180) // 6) + 1
                epsg = 25800 + utm_zone
            result = download_catastro_gml(
                args.theme, bounds, args.output, zone_id=zone.zone_id,
                epsg=epsg, timeout=args.timeout,
            )
            data, manifest, count, digest = result
            print(json.dumps({
                "data": str(data),
                "manifest": str(manifest),
                "theme": args.theme,
                "zone": zone.zone_id,
                "epsg": epsg,
                "features": count,
                "sha256": digest,
                "raw_gml_preserved": True,
            }, ensure_ascii=False, indent=2))
        elif args.command == "catastro" and args.catastro_command == "export-geojson":
            output, manifest, count, digest = export_catastro_geojson(args.source, args.output)
            print(json.dumps({
                "source": str(args.source),
                "derived_layer": str(output),
                "manifest": str(manifest),
                "features": count,
                "sha256": digest,
                "raw_source_preserved": True,
                "provenance_verified": True,
            }, ensure_ascii=False, indent=2))
        elif args.command == "catastro" and args.catastro_command == "inspect":
            result = inspect_catastro_wfs(args.theme, timeout=args.timeout)
            print(json.dumps({
                "provider": "Dirección General del Catastro",
                "theme": result.theme,
                "endpoint": result.endpoint,
                "version": result.version,
                "title": result.title,
                "feature_types": [
                    {"name": item.name, "title": item.title}
                    for item in result.feature_types
                ],
                "operations": list(result.operations),
                "output_formats": list(result.output_formats),
                "capability": "discovered",
                "download_implemented": True,
                "read_only": True,
            }, ensure_ascii=False, indent=2))
        elif args.command == "inventory":
            registry = ZoneRegistry(args.registry)
            zone = next((item for item in registry.list() if item.zone_id == args.zone), None)
            if zone is None:
                raise ValueError(f"Unknown project zone: {args.zone}")
            from earthdetail.zone_inventory import build_zone_inventory
            result = build_zone_inventory(zone.zone_id, args.data_dir)
            rendered = json.dumps(result, ensure_ascii=False, indent=2)
            if args.output:
                if args.output.exists():
                    raise FileExistsError(f"Refusing to overwrite inventory report: {args.output}")
                args.output.parent.mkdir(parents=True, exist_ok=True)
                with args.output.open("x", encoding="utf-8", newline="\n") as handle:
                    handle.write(rendered + "\n")
            print(rendered)
        elif args.command == "review":
            queue = ReviewQueue(args.queue)
            if args.review_command == "import":
                count = queue.import_geojson(load_geojson(args.file), args.zone, args.source)
                print(f"Imported {count} new proposed candidate(s).")
            elif args.review_command == "list":
                print(json.dumps([
                    {"candidate_id": item.candidate_id, "zone_id": item.zone_id,
                     "source": item.source, "status": item.status,
                     "properties": item.properties, "created_at": item.created_at,
                     "updated_at": item.updated_at}
                    for item in queue.list()
                ], ensure_ascii=False, indent=2))
            elif args.review_command == "decide":
                item = queue.decide(args.candidate_id, args.decision, args.note)
                print(f"{item.candidate_id}: {item.status}")
            elif args.review_command == "export":
                count = queue.export_accepted(args.destination)
                print(f"Exported {count} accepted candidate(s) to {args.destination}")
        elif args.command == "osm" and args.osm_command == "inspect":
            result = discover_osm(
                (args.west, args.south, args.east, args.north),
                endpoint=args.endpoint, timeout=args.timeout,
            )
            print(json.dumps({
                "endpoint": result.endpoint,
                "osm_base_timestamp": result.osm_base_timestamp,
                "elements": result.element_count,
                "nodes": result.node_count,
                "ways": result.way_count,
                "relations": result.relation_count,
                "buildings": result.buildings,
                "roads": result.roads,
                "paths": result.paths,
                "water_features": result.water_features,
                "attribution": "© OpenStreetMap contributors (ODbL)",
                "read_only": True,
            }, ensure_ascii=False, indent=2))
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        parser.exit(2, f"earthdetail: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
