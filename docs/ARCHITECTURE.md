# Architecture

## Components

1. **Connectors (planned):** OSM/Overpass, Overture GeoParquet, PNOA orthophotos and LiDAR, BTN, Catastro INSPIRE, SIGPAC and other documented sources.
2. **Ingestion:** immutable source snapshots, checksums, licence and attribution metadata, acquisition timestamps and CRS detection.
3. **Normalisation:** CRS transforms, geometry repair with before/after audit, spatial indexing, deduplication and conflation.
4. **Analysis:** deterministic rules first; optional ML inference later. Every inference records model/version, confidence and evidence.
5. **Review:** map-based human review of candidate changes and source evidence.
6. **Exports:** GeoPackage/GeoJSON for review; a separate BeamNG companion format only after compatibility is tested. OSM changes remain a separate human-approved workflow.
7. **Desktop shell:** local Windows GUI, with a packaged portable executable or installer once the core is stable.

## Non-goals for 0.1

- No automatic OSM writes or changesets.
- No direct modifications to BeamNG.Earth or BeamNG.Earth-data.
- No public hosted service or paid infrastructure.
- No assumption that a source is OSM-compatible until exact terms are checked.

## Coordinate reference systems

Store source CRS as supplied. Use EPSG:4326 for interchange and an appropriate local projected CRS for metric operations. For Azabal, evaluate ETRS89 / UTM zone 29N (EPSG:25829); never silently relabel coordinates. Record every transformation.

## Planned user workflow

Download -> launch -> select area/data -> inspect sources and licences -> run analysis -> review findings on a map -> export an approved dataset/report. The app should work locally and keep raw data on the user's machine.
