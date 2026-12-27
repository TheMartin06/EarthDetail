# EarthDetail

Independent, evidence-backed geospatial QA and enrichment toolkit for preparing reviewed data for BeamNG.Earth and other mapping workflows.

**Latest stable release:** 0.3.0. **Current development target:** 0.4.0 (integration and validation in progress). EarthDetail now provides a multi-source local map workspace with bounded PNOA WMS imagery, persistent independent vector layers, read-only OSM discovery and snapshots, GeoJSON validation, cross-source comparison, feature-level inspection and a provenance-aware human-review queue.

The desktop interface is being localized Spanish-first. The navigation, source/review/map controls, explanatory panels, main OSM discovery workflow and an in-app Help tab now use Spanish; the complete guide is in [docs/GUI_GUIDE_ES.md](docs/GUI_GUIDE_ES.md). Technical names such as EPSG, GeoJSON, COG and provider identifiers remain unchanged where translating them would cause ambiguity.\n\nThe desktop comparison workflow produces readable reports, overlays source A and B on the map, lists individual features and lets a reviewer highlight and transfer a selected feature into the review queue. Candidate provenance includes the source file path, SHA-256 and verified sidecar manifest metadata when available. The map workspace now uses a resizable side panel for layer management and a dominant map canvas. It can keep multiple local GeoJSON and saved OSM JSON layers visible independently. It can also open a local PNOA GeoTIFF/COG as a bounded georeferenced preview behind vector layers; the full-resolution original remains untouched. It can also prepare an acquired Overture GeoParquet extract as a provenance-verified GeoJSON derivative in a background worker and load it as a new independent layer; the raw file remains unchanged.

**Important boundaries:** PNOA has a product catalogue, dated regional status snapshot, bounded WMS display images, MTN25 grid intersection and read-only inspection of individual CNIG file records (filename, date, format, size, scale and CRS). Automatic matching of a grid sheet to the CNIG spatial-search result and direct COG downloads are not yet implemented. LiDAR, BTN and SIGPAC acquisition connectors are not yet implemented. PNOA COG viewing currently uses a decimated visual preview, not full-resolution tiled rendering. Catastro supports bounded raw GML acquisition and provenance-verified GeoJSON map conversion for saved project zones (conversion dependencies remain optional). The map is read-only and expects WGS84/EPSG:4326 vector coordinates. Possible spatial matches require human verification. EarthDetail does not automatically upload edits to OSM or modify BeamNG.Earth.

## Download and updates

The normal Windows distribution is a single executable named `EarthDetail-Windows-x64.exe`. Download it from the Assets section of the [latest GitHub Release](https://github.com/TheMartin06/EarthDetail/releases/latest) and run it; no Python installation or ZIP extraction should be needed.

The desktop app includes a Check for updates action. It checks the latest stable GitHub Release, downloads the executable, verifies its size and SHA-256 against GitHub's published digest, and stages it safely. Close and reopen EarthDetail using the same shortcut to start the new version. See [docs/UPDATES_AND_INSTALLER.md](docs/UPDATES_AND_INSTALLER.md).

## Development quick start

1. Install Python 3.11 or newer.
2. Clone or download this repository.
3. Open PowerShell in the project folder and run:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev,desktop,pnoa-raster]"
pytest
earthdetail validate data/examples/azabal-buildings.geojson --report validation.md
earthdetail compare source-a.geojson source-b.geojson --format markdown --report comparison.md
earthdetail review --queue .\earthdetail-project\review-queue.json list
earthdetail-desktop
```

See [docs/USER_GUIDE.md](docs/USER_GUIDE.md) for the desktop workflows. The example dataset is synthetic and does not represent real buildings.

## PNOA local COG preview (0.4.0 groundwork)

Install the optional raster dependencies with `pip install -e ".[pnoa-raster,desktop]"`.
In the Map viewer, choose **Open local PNOA COG…** and select a downloaded
GeoTIFF/COG. EarthDetail reads a bounded preview, transforms the declared
raster CRS to WGS84 and places it behind vector layers. It never rewrites the
original file. The preview is visually stretched for display and must not be
used for measurements or analysis. A missing CRS is rejected rather than
guessed. See [docs/PNOA_COG_PREVIEW.md](docs/PNOA_COG_PREVIEW.md).

## Overture Maps acquisition (0.4.0 groundwork)

Install the optional connector with `pip install -e ".[overture,dev,desktop]"`. Discover the current official release with `earthdetail overture latest`, then acquire one feature type for a bounded WGS84 area:

```powershell
earthdetail overture download building --registry "$env:LOCALAPPDATA/EarthDetail/project/zones.json" --zone azabal --output data/raw/azabal-buildings.parquet
```

The connector resolves the area from the existing project zone registry, caps each bbox at 2 degrees per side, preserves the acquired extract as GeoParquet, refuses to overwrite an existing file, and writes a SHA-256 provenance manifest. Review Overture's product-specific licensing and attribution caveats before redistribution.

See [docs/OVERTURE_ACQUISITION.md](docs/OVERTURE_ACQUISITION.md). After acquisition, create a separate map-ready derivative with `pip install -e ".[overture-map]"` and `earthdetail overture export-geojson data/raw/azabal-buildings.parquet --output data/processed/azabal-buildings.geojson`, or use **Prepare Overture GeoParquet layer…** in the Map viewer. Raw GeoParquet is retained unchanged; the derived GeoJSON gets its own manifest. See [docs/OVERTURE_MAP_EXPORT.md](docs/OVERTURE_MAP_EXPORT.md).


## Catastro INSPIRE acquisition (0.4.0 groundwork)

Install the optional projection dependency with `pip install -e ".[catastro]"`.
Acquire a bounded theme for an existing saved zone:

```powershell
earthdetail catastro download buildings --registry "$env:LOCALAPPDATA/EarthDetail/project/zones.json" --zone azabal --output data/raw/azabal-buildings.gml
```

The connector preserves raw GML, writes a SHA-256 manifest, infers the ETRS89
UTM zone from the saved AOI, and enforces the published 4 km² / 5,000-feature
service limits. Larger zones must currently be split manually. See
[docs/CATASTRO_ACQUISITION.md](docs/CATASTRO_ACQUISITION.md).

## Principles

- Keep EarthDetail independent from BeamNG.Earth and BeamNG.Earth-data.
- Preserve source, licence, acquisition date, CRS, checksum and processing history.
- Separate observations, candidate proposals and accepted exports.
- Human review is mandatory before any OSM edit.
- Prefer free, local-first tooling; no paid infrastructure requirement.
- Never commit credentials, private data or restricted source datasets.

## Project layout

- `src/earthdetail/`: core library, CLI, desktop shell, updater and source catalogue
- `data/raw/`: local source datasets (ignored by Git)
- `data/processed/`: derived datasets (ignored by Git)
- `docs/`: architecture, policy, pilot plan and workflows
- `tests/`: automated tests

## Documentation

- [Desktop user guide](docs/USER_GUIDE.md)
- [Candidate review workflow](docs/REVIEW_WORKFLOW.md)
- [Cross-source comparison](docs/CROSS_SOURCE_COMPARISON.md)
- [Map layer model](docs/MAP_LAYER_MODEL.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Automatic acquisition design](docs/AUTOMATIC_ACQUISITION.md)
- [OSM discovery](docs/OSM_DISCOVERY.md)
- [PNOA WMS inspection](docs/PNOA_WMS_INSPECTION.md)
- [Data policy](docs/DATA_POLICY.md)
- [Dataset manifests](docs/MANIFESTS.md)
- [Catastro acquisition](docs/CATASTRO_ACQUISITION.md)
- [PNOA WMS cache](docs/PNOA_WMS_CACHE.md)
- [PNOA product catalogue and coverage](docs/PNOA_PRODUCT_CATALOGUE.md)
- [Official MTN25 sheet discovery](docs/MTN25_SHEET_DISCOVERY.md)
- [CNIG PNOA file-record inspection](docs/PNOA_FILE_RECORDS.md)
- [Map workspace and layer controls](docs/MAP_WORKSPACE.md)
- [Overture map export](docs/OVERTURE_MAP_EXPORT.md)
- [Azabal pilot](docs/AZABAL_PILOT.md)
- [Updates and installer](docs/UPDATES_AND_INSTALLER.md)
