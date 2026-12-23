# EarthDetail

Independent, evidence-backed geospatial QA and enrichment toolkit for preparing reviewed data for BeamNG.Earth and other mapping workflows.

**Current status:** 0.1.0 development preview. The desktop app includes cumulative project zones, bounded read-only OSM discovery, local OSM snapshots with SHA-256 provenance manifests, official PNOA WMS capabilities inspection, GeoJSON QA, and a first read-only local vector map viewer for GeoJSON and saved OSM snapshots. The map has pan/zoom and basic layer visibility. It is not yet a full GIS editor, has no online basemap, and does not download PNOA imagery or LiDAR. No OSM edits, no BeamNG.Earth changes, and no automatic downloads of national datasets.

## Download and updates

The intended normal-user distribution is a single Windows executable named EarthDetail-Windows-x64.exe. Download it from the Assets section of the latest GitHub Release and double-click it; no Python installation or ZIP extraction should be needed.

The desktop app includes a Check for updates action. It checks the latest stable GitHub Release, downloads the executable, verifies its size and SHA-256 against GitHub's published digest, and stages it safely. Close and reopen EarthDetail using the same shortcut to start the new version. See docs/UPDATES_AND_INSTALLER.md.

Until the first stable Release exists, Windows test builds are available from the repository's Actions workflow artifacts. GitHub wraps workflow artifacts in ZIP files; normal Releases will contain the raw EXE directly.

## Development quick start

1. Install Python 3.11 or newer.
2. Clone or download this repository.
3. Open PowerShell in the project folder and run:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev,desktop]"
pytest
earthdetail validate data/examples/azabal-buildings.geojson --report validation.md
earthdetail hash data/examples/azabal-buildings.geojson
earthdetail manifest show path/to/dataset.manifest.json
earthdetail manifest verify path/to/dataset.manifest.json path/to/source-file
earthdetail zones --registry .\\earthdetail-project\\zones.json add azabal-core Azabal -6.32 40.28 -6.28 40.32
earthdetail zones --registry .\\earthdetail-project\\zones.json list
earthdetail osm inspect -6.32 40.28 -6.28 40.32
earthdetail-desktop
```

The example dataset is synthetic and does not represent real buildings.

## Principles

- Keep EarthDetail independent from BeamNG.Earth and BeamNG.Earth-data.
- Preserve source, licence, acquisition date, CRS, checksum and processing history.
- Separate observations, candidate proposals and accepted exports.
- Human review is mandatory before any OSM edit.
- Prefer free, local-first tooling; no paid infrastructure requirement.
- Never commit credentials, private data or restricted source datasets.

## Project layout

- src/earthdetail/: core library, CLI, desktop shell, updater and source catalogue
- data/raw/: local source datasets (ignored by Git)
- data/processed/: derived datasets (ignored by Git)
- docs/: architecture, policy, pilot plan and acquisition design
- tests/: automated tests

## Desktop user guide\n\nSee [docs/USER_GUIDE.md](docs/USER_GUIDE.md) for installation, the local data folder, zones, OSM discovery and snapshots, PNOA inspection, map viewer controls, GeoJSON QA, updates and known limitations. The map viewer currently reads WGS84 GeoJSON and saved Overpass JSON only; it does not edit geometry or load imagery.\n\nSee docs/ARCHITECTURE.md, docs/AUTOMATIC_ACQUISITION.md, docs/OSM_DISCOVERY.md, docs/PNOA_WMS_INSPECTION.md, docs/DATA_POLICY.md, docs/MANIFESTS.md, docs/AZABAL_PILOT.md and docs/UPDATES_AND_INSTALLER.md.
