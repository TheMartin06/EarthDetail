# Overture Maps acquisition

EarthDetail's Overture connector uses the official `overturemaps` Python client and its STAC-indexed cloud GeoParquet data. The official client supports bounding-box extraction and can write GeoParquet without first materialising a planet-wide dataset.

## Install the optional connector

```powershell
pip install -e ".[overture,dev,desktop]"
```

## Discover the current release

```powershell
earthdetail overture latest
```

EarthDetail reads `https://stac.overturemaps.org/catalog.json` and records the exact latest release identifier.

## Acquire a bounded area

```powershell
earthdetail overture download building --registry "$env:LOCALAPPDATA/EarthDetail/project/zones.json" --zone azabal --output data/raw/azabal-buildings.parquet
```

The command resolves the exact bounds from the saved project zone registry; it refuses to proceed if the zone is missing. Each acquisition accepts a maximum 2° width and height, requires an explicit output path, and refuses to overwrite an existing file. A successful acquisition creates a GeoParquet extract and a sibling `.manifest.json` containing the release, area, product, attribution, licence caveat, acquisition date and SHA-256.

## Prepare a map layer

After acquisition, create a separate GeoJSON derivative:

```powershell
earthdetail overture export-geojson data/raw/azabal-buildings.parquet data/processed/azabal-buildings.geojson
```

The exporter refuses a missing or checksum-mismatched raw-source manifest, does not overwrite existing outputs, and records the original file hash, source licence and attribution in the derivative manifest. Open the resulting GeoJSON from the Map viewer tab; the raw GeoParquet remains untouched.

## Licensing and attribution

Overture states that its data is generally distributed under CDLA-Permissive-2.0, but content derived from OpenStreetMap can carry ODbL 1.0 obligations. EarthDetail therefore records the default licence plus a source-specific exception warning. Review the current release's STAC collection metadata and feature-level provenance before redistribution or any OSM import. Public access is not a blanket redistribution permission.

## Important boundaries

- This connector downloads only the requested feature type and bounding box; it does not fetch the entire global dataset.
- GeoParquet is retained as the acquired extract. Any conversion to GeoJSON for map display must be a separate derived output. The exporter requires the original acquisition manifest and verifies its SHA-256 before conversion; the derived manifest inherits the recorded source licence and attribution.
- The official client uses the STAC release identifier passed to its API; the same identifier is saved in the manifest.
- The connector does not upload edits to OSM or alter BeamNG.Earth.
- An empty result, network error or invalid response is surfaced as a failed acquisition; no success manifest is fabricated.
