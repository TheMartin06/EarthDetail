# EarthDetail

Independent, evidence-backed geospatial QA and enrichment toolkit for preparing reviewed data for BeamNG.Earth and other mapping workflows.

**Current development version:** 0.2.0. EarthDetail now includes cumulative project zones, bounded read-only OpenStreetMap discovery, local OSM snapshots with SHA-256 provenance manifests, official PNOA WMS capabilities inspection, GeoJSON QA, a local vector map viewer, and a persistent human-review queue for candidate GeoJSON features. The CLI and desktop app offer a conservative comparison of two WGS84 GeoJSON datasets, separating exact geometry matches, possible bounding-box correspondences and unmatched features. The desktop comparison view can also display both sources as a simplified orange/blue map overlay.

The review queue supports deduplicated imports, explicit accept/reject decisions with an audit history, and local export of accepted candidates only. Comparison reports can be saved as JSON or Markdown; the map overlay is a visual screening aid, not a feature-by-feature selection tool and does not prove equivalence. Nothing uploads to OSM or modifies BeamNG.Earth. Geometry editing, PNOA imagery/LiDAR downloads and national dataset connectors remain future work.

## Download and updates

The intended normal-user distribution is a single Windows executable named `EarthDetail-Windows-x64.exe`. Download it from the Assets section of the latest GitHub Release and double-click it; no Python installation or ZIP extraction should be needed.

The desktop app includes a Check for updates action. It checks the latest stable GitHub Release, downloads the executable, verifies its size and SHA-256 against GitHub's published digest, and stages it safely. Close and reopen EarthDetail using the same shortcut to start the new version. See [docs/UPDATES_AND_INSTALLER.md](docs/UPDATES_AND_INSTALLER.md).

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
earthdetail compare source-a.geojson source-b.geojson --report comparison.json
earthdetail compare source-a.geojson source-b.geojson --format markdown --report comparison.md
earthdetail hash data/examples/azabal-buildings.geojson
earthdetail zones --registry .\earthdetail-project\zones.json add azabal-core Azabal -6.32 40.28 -6.28 40.32
earthdetail zones --registry .\earthdetail-project\zones.json list
earthdetail osm inspect -6.32 40.28 -6.28 40.32
earthdetail review --queue .\earthdetail-project\review-queue.json import candidates.geojson --zone azabal-core --source manual-review
earthdetail review --queue .\earthdetail-project\review-queue.json list
earthdetail-desktop
```

See [docs/REVIEW_WORKFLOW.md](docs/REVIEW_WORKFLOW.md) for the full review commands and decision/export rules. The example dataset is synthetic and does not represent real buildings.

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
- [Architecture](docs/ARCHITECTURE.md)
- [Automatic acquisition design](docs/AUTOMATIC_ACQUISITION.md)
- [OSM discovery](docs/OSM_DISCOVERY.md)
- [PNOA WMS inspection](docs/PNOA_WMS_INSPECTION.md)
- [Data policy](docs/DATA_POLICY.md)
- [Dataset manifests](docs/MANIFESTS.md)
- [Azabal pilot](docs/AZABAL_PILOT.md)
- [Updates and installer](docs/UPDATES_AND_INSTALLER.md)
