# Architecture

## Current components (0.4.0 candidate)

1. **Implemented read-only connectors and discovery:** OpenStreetMap/Overpass discovery and local snapshots; Overture STAC release discovery and bounded GeoParquet acquisition; Catastro INSPIRE WFS bounded GML acquisition; PNOA WMS capabilities and bounded map imagery; PNOA product/coverage discovery and local GeoTIFF/COG preview; MTN25 grid intersection and read-only CNIG file-record inspection.
2. **Local ingestion and provenance:** independent local source layers, immutable raw acquisitions, SHA-256 manifests, licence/attribution metadata, acquisition dates, source CRS and recorded processing.
3. **Normalisation and validation:** explicit WGS84 GeoJSON/OSM validation, CRS checks, bounded reprojection for derived layers, geometry-part preservation and optional GeoParquet/GML-to-GeoJSON conversion.
4. **Comparison and analysis:** deterministic cross-source comparison, feature inventory, exact/approximate candidate matching and readable Markdown/JSON reports.
5. **Review:** local human-review queue with explicit accept/reject decisions, provenance and history. Acceptance is not an OSM upload.
6. **Exports:** separate derived GeoJSON and accepted-candidate exports. Raw sources remain unchanged. No direct BeamNG companion/world-generation export is implemented yet.
7. **Desktop shell:** local PySide6 application and single-file Windows x64 executable workflow.

## Planned or incomplete integrations

- Direct PNOA COG/orthophoto acquisition from discovered CNIG sheet records.
- LiDAR/LAZ acquisition and point-cloud inspection.
- BTN and SIGPAC connectors.
- Full-resolution tiled COG rendering, raster analysis and measurement.
- Automated conflation, advanced topology repair and optional ML feature inference.
- A tested BeamNG.Earth companion export workflow.
- OSM write/upload workflow (intentionally not automated; any future editing must remain explicitly human-approved).

A source listed in the catalogue is not necessarily an implemented acquisition connector. Consult the source-specific documentation and in-app status before assuming availability.

## Project-wide boundaries

- No automatic OSM writes or changesets.
- No direct modifications to BeamNG.Earth or BeamNG.Earth-data.
- No public hosted service or paid infrastructure requirement.
- No assumption that a source is OSM-compatible until exact product terms are checked.
- Raw datasets stay local and outside version control by default.

## Coordinate reference systems

Store source CRS as supplied. Use EPSG:4326 for interchange and an appropriate local projected CRS for metric operations. For Azabal, evaluate ETRS89 / UTM zone 29N (EPSG:25829); never silently relabel coordinates. Record every transformation.

## Intended user workflow

Define area -> discover sources and licences -> acquire bounded source snapshots -> validate and compare -> inspect findings on a map -> review candidates -> export approved derivatives/reports. The app should work locally and keep raw data on the user's machine.
