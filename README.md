# EarthDetail Core

Independent, evidence-backed geospatial QA and enrichment toolkit for preparing reviewed data for BeamNG.Earth and other mapping workflows.

**Current status:** 0.1.0 foundation. Read-only: no OSM edits, no BeamNG.Earth changes, no deployments, and no external data downloads.

## Quick start (Windows)

1. Install Python 3.11 or newer.
2. Download or clone this repository.
3. Open PowerShell in the project folder and run:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
pytest
earthdetail validate data/examples/azabal-buildings.geojson --report validation.md
```

The example dataset is synthetic and does not represent real buildings.

## Planned user experience

The target is a Windows installer or portable `.exe`: download, launch, choose data, run analysis, inspect a map and export reviewed results. The executable will wrap a local desktop application and bundle the Python runtime; it should not require users to install Python. Packaging is planned after the core data pipeline and UI are stable.

## Principles

- Keep EarthDetail independent from BeamNG.Earth and BeamNG.Earth-data.
- Preserve source, licence, acquisition date, CRS, checksum and processing history.
- Separate observations, candidate proposals and accepted exports.
- Human review is mandatory before any OSM edit.
- Prefer free, local-first tooling; no paid infrastructure requirement.
- Never commit credentials, private data or restricted source datasets.

## Project layout

- `src/earthdetail/`: core library and CLI
- `data/raw/`: local source datasets (ignored by Git)
- `data/processed/`: derived datasets (ignored by Git)
- `docs/`: architecture, policy and pilot plan
- `tests/`: automated tests

See [Architecture](docs/ARCHITECTURE.md), [Data policy](docs/DATA_POLICY.md), and [Azabal pilot](docs/AZABAL_PILOT.md).
