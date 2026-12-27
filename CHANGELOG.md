# Changelog

All notable project changes are recorded here. EarthDetail is in early development; releases are development previews, not feature-complete GIS software.

## [Unreleased] — 0.4.0 development

### Reliability and validation
- Hardened Catastro, Overture and provenance exports against destination overwrites and unsafe temporary-file collisions.
- Added strict WGS84/GeoJSON and OSM structure validation, including malformed coordinate arrays, CRS declarations, OSM identifiers and node references.
- Improved multipart geometry rendering so separate lines, polygon rings and geometry members are not joined accidentally.
- Expanded Windows packaging to include the optional GIS stack and added a frozen-EXE GIS self-test.
- Improved PNOA WMS zoom refresh behavior with bounded image dimensions and stale-response protection.
- Corrected local map-view east-west scale for compact areas around the latitude of the displayed extent.

### Validation status
- Automated Python suite and Windows packaged GIS/startup checks pass on the current integration candidate.
- Real-data visual alignment and clean-machine Windows acceptance testing remain outstanding; this section is not a release declaration.

## [0.3.0] - 2026-12-24

### Added
- Readable Markdown comparison reports in the desktop app and CLI, while preserving JSON output for scripts.
- Configurable polygon-overlap and approximate line/point-distance thresholds in desktop source comparison.
- Side-by-side source overlay in the map viewer, with distinct source A/B styling.
- Validated feature inventory for both comparison inputs, including generated display IDs when source IDs are absent.
- Individual feature selection, map highlighting and transfer into the human-review queue.
- Source provenance retention for reviewed comparison features, including source path, SHA-256 and verified sidecar manifest metadata when available.
- Candidate review filters by decision status and source text, with full-queue counters.
- PNOA WMS map background loading with live layer discovery, saved-zone extents and bounded image requests.
- Persistent independent map source layers for multiple local GeoJSON and saved OSM JSON inputs, with per-layer visibility, reload, detach and startup restoration.
- Documentation for the expanded comparison, review, PNOA map background and multi-source layer workflows.

### Changed
- The map viewer now supports multiple independent local vector source layers instead of replacing the previously loaded source.
- Comparison results are presented as reviewable reports and map overlays rather than requiring users to inspect raw JSON.
- Layer registry documentation now describes the integrated desktop workflow and its current boundaries.

### Safety and limitations
- Possible spatial matches remain unverified candidates and require human inspection.
- Source files remain unchanged; detaching a layer does not delete its underlying file.
- PNOA imagery is requested as a bounded WMS display image; this release does not provide raw orthophoto or LiDAR dataset downloads.
- The map viewer remains read-only and currently supports local WGS84 GeoJSON and saved OSM JSON vectors.
- No automatic OSM upload, external dataset write, or direct BeamNG.Earth world-generation integration is performed.

## [0.2.0] - 2026-12-23

### Added
- Conservative cross-source comparison for two WGS84 GeoJSON FeatureCollections.
- Persistent local candidate review queue with duplicate-safe imports, explicit accept/reject decisions and review history.
- Local export of accepted candidates only, with EarthDetail review metadata.
- CLI commands for comparison and candidate review.
- Initial desktop source comparison and candidate review interfaces.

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

[0.3.0]: https://github.com/TheMartin06/EarthDetail/releases/tag/v0.3.0
[0.2.0]: https://github.com/TheMartin06/EarthDetail/releases/tag/v0.2.0
[0.1.0]: https://github.com/TheMartin06/EarthDetail/releases/tag/v0.1.0
