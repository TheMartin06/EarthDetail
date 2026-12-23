# Changelog

All notable project changes are recorded here. EarthDetail is in early development; releases are development previews, not feature-complete GIS software.

## [0.2.0] - 2026-12-23

### Added
- Conservative comparison of two WGS84 GeoJSON FeatureCollections: exact geometry matches, possible same-category polygon envelope overlaps, approximate line/point envelope proximity and unmatched features. Candidate distances are included for manual review.
- CLI `earthdetail compare` with configurable overlap threshold and JSON report output.
- Documentation describing comparison limits and human-review requirements.
- Persistent local candidate review queue for GeoJSON FeatureCollections.
- Deterministic candidate IDs and duplicate-safe re-imports per zone and source label.
- Explicit accept/reject decisions with timestamped review history and optional reviewer notes.
- Local GeoJSON export containing accepted candidates only, with EarthDetail review metadata and full review history.
- Candidate imports reject malformed GeoJSON geometry before it enters the review queue.
- Desktop candidate detail inspection for full properties, geometry and review history.
- CLI commands for importing, listing, deciding and exporting candidates.
- Automated tests for persistence, deduplication, decisions and export filtering.
- Documentation for the review workflow and its safety boundaries.

### Safety
- Candidate import never implies acceptance.
- Rejected and undecided features are excluded from accepted exports.
- No OSM upload, BeamNG.Earth modification or external write is performed.

## [0.1.0] - 2026-12-23

### Added
- Initial dependency-free geospatial core, GeoJSON validation and Markdown reports.
- Dataset provenance manifests with SHA-256 source verification.
- Cumulative local project-zone registry and WGS84 area-of-interest primitives.
- Bounded read-only OpenStreetMap discovery through Overpass.
- Optional local OSM JSON snapshots with provenance manifests.
- Read-only GetCapabilities inspection for the current and historical IGN PNOA WMS services.
- PySide6 desktop application and Windows single-file executable build workflow.
- Verified stable-release updater foundation.
- First local vector Map viewer for WGS84 GeoJSON and saved OSM snapshots, with pan, zoom and basic layer visibility.
- Desktop user guide and documented current limitations.

### Not included yet
- PNOA imagery or LiDAR download and rendering.
- Catastro, BTN or SIGPAC live connectors.
- Cross-source conflation, completeness scoring or automated feature proposals.
- Geometry editing, snapping, digitising or map-based change review.
- OSM upload or direct BeamNG.Earth integration.

[0.2.0]: https://github.com/TheMartin06/EarthDetail/releases/tag/v0.2.0
[0.1.0]: https://github.com/TheMartin06/EarthDetail/releases/tag/v0.1.0
