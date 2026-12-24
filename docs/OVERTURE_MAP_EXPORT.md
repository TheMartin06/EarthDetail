# Overture GeoParquet map export

EarthDetail keeps an acquired Overture GeoParquet extract as immutable raw source
data. The map viewer currently consumes GeoJSON, so the export command creates
a separate derived layer under the project's processed-data area.

## Install

For source installations:

```powershell
pip install -e ".[overture-map]"
```

The optional extra includes the Overture client and GeoPandas. The Windows
single-file release does not yet bundle these larger optional dependencies;
this command is therefore currently available in a source installation with
the extra installed, not guaranteed in the standalone EXE.

## Export

```powershell
earthdetail overture export-geojson data/raw/azabal-buildings.parquet --output data/processed/azabal-buildings.geojson
```

The command:
- refuses to overwrite an existing output;
- refuses sources larger than 2 GiB and layers above one million features;
- requires a declared source CRS and transforms to EPSG:4326;
- validates that the resulting file is a GeoJSON FeatureCollection;
- preserves the raw GeoParquet file unchanged;
- writes a sidecar manifest with the derivative SHA-256 and source SHA-256.

The derivative manifest records that source licence and attribution must be
carried forward. It does not grant redistribution rights. Check the original
acquisition manifest and all source-specific Overture licence exceptions before
sharing or exporting the layer.

## Important limits

This is a format conversion for map display, not a conflation, geometry repair,
or semantic enrichment step. It does not claim that a feature is complete,
correct, or suitable for OSM. Human review remains required before any external
publication.
