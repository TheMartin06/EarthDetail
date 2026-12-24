# EarthDetail 0.4.0 — Source discovery and selective acquisition

## Product goal

Move EarthDetail from a map that mainly displays user-provided files and bounded WMS images toward a source-aware geospatial workspace. A user should be able to choose a saved area, discover what trusted providers can supply there, inspect coverage and terms, and selectively acquire useful data without losing the original source or its provenance.

This milestone is a foundation, not a promise to integrate every listed provider or identify every small physical object. Keep the application free to use, local-first where practical, and independent from BeamNG.Earth.

## P0 — Make the map a dependable workspace

- Inspect individual map features and show their attributes, layer, source, acquisition date, licence and confidence/provenance when available.
- Improve layer controls: visibility, ordering and opacity, with persisted settings.
- Make the active area of interest visible and reusable across map and source workflows.
- Make CRS explicit. Support safe transformation for common source CRSs using the optional geospatial stack; never silently treat projected coordinates as WGS84.
- Preserve the existing PNOA WMS background and independent local vector layers.
- Keep source layers read-only; derived EarthDetail layers remain separate.

## P0 — Real source discovery, not catalogue-only claims

- Introduce a provider-neutral source result model with: provider/product, data theme, geographic coverage, update/edition date, spatial resolution or scale where known, CRS, access method, licence/attribution, data size where discoverable, and explicit capability status.
- Distinguish clearly between: catalogue entry, live service discovered, preview available, selective download implemented, and data acquired.
- Add live service inspection for official services where their published capabilities support it:
  - PNOA/IGN imagery and elevation services.
  - Catastro INSPIRE WMS/WFS/ATOM services.
  - SIGPAC WMS and published OGC endpoints.
- Do not infer download support from a WMS GetCapabilities response. WMS is a display service unless a separate download capability is verified.
- Keep service requests bounded, time-limited, HTTPS where supported, and performed off the UI thread.

## P1 — First repeatable selective acquisition connectors

Prioritise a small number of useful, testable connectors over many incomplete integrations.

1. **Overture Maps**: discover the latest published release from its official STAC catalogue and selectively acquire supported feature types (initially buildings and transportation) for a saved AOI. Use the official client or documented cloud-native access; never download planet-scale datasets for a local task.
2. **Catastro INSPIRE**: investigate and implement bounded WFS feature queries for parcels and buildings only after confirming service version, spatial filtering, pagination/limits, output CRS and applicable reuse terms. Keep ATOM municipality downloads as a separate, explicitly larger workflow.
3. **PNOA / SIGPAC**: add map previews where capabilities and terms permit. Treat image previews as display products; do not label them as downloaded source datasets.

For every acquisition:
- Store the original response/file under the project's raw-data area without modifying it.
- Generate a SHA-256 checksum and a sidecar manifest.
- Record exact source URL/product, provider, licence, attribution, acquisition time, CRS, AOI, source edition/date, and processing steps.
- Put transformed/normalised outputs in a separate derived-data area.
- Show the user the expected size and licence/attribution before a potentially large download whenever metadata allows.
- Provide bounded downloads, progress, cancellation and clear partial-download cleanup.
- Never overwrite an existing raw source silently.

## P1 — Source-aware project workflow

- Let a user choose one or more saved AOIs and view which providers have confirmed coverage.
- Show source status and limitations in the UI rather than presenting planned connectors as available.
- Add acquired datasets to the map as independent layers without deleting or rewriting their raw originals.
- Preserve provenance from acquired dataset through comparison and candidate review.
- Keep snapshots and historical acquisitions; new editions add records rather than erasing prior data.

## P2 — Data enrichment groundwork

- Improve cross-source matching with robust geometry-aware operations when the optional geospatial libraries are installed.
- Track observed, detected and inferred evidence separately, with confidence and method metadata.
- Add a gap/change report that points to evidence and uncertainty; do not auto-accept candidates.
- Keep small/hidden infrastructure (e.g. culverts) explicitly uncertain unless source resolution genuinely supports detection.

## Non-goals for 0.4.0

- Automatic edits or uploads to OpenStreetMap or other third-party datasets.
- Deep changes to BeamNG.Earth or assumptions that its add-on API can inject arbitrary map geometry.
- Paid APIs, paid hosting or paid imagery.
- Full photogrammetry reconstruction or a global LiDAR processing pipeline.
- Claiming that every lamp, drain, fence or other small object can be detected from available data.
- Replacing or silently merging original source datasets.
- A full localisation overhaul unless it is required to support the source workflow safely.

## Architecture and quality constraints

- Keep EarthDetail independent of the BeamNG.Earth repositories.
- Keep network operations bounded, cancellable where practical, and outside the GUI thread.
- Use provider adapters behind stable interfaces; UI code must not contain provider-specific parsing logic.
- Test parsers and request construction with fixtures/mocks; CI must not depend on external services being online.
- Add integration/smoke checks that can be run manually against official services, but do not make flaky live-service checks mandatory in CI.
- Preserve backwards compatibility for existing project registries, review queues, manifests and CLI commands.
- Document licensing and attribution per product, not just per provider. Publicly reachable does not mean unrestricted reuse.

## Delivery sequence

1. Audit current map, AOI, manifest, layer and network code; define provider-neutral discovery/acquisition models.
2. Improve map feature inspection and persisted layer controls.
3. Implement and test live capability discovery for selected official services.
4. Implement one selective acquisition connector end-to-end (Overture first), including raw storage, manifest, checksum and map loading.
5. Evaluate Catastro WFS and SIGPAC/PNOA integration against real service capabilities and reuse terms; implement only what can be bounded and tested.
6. Run regression tests, Windows CI build, and a manual Azabal acceptance pass before tagging 0.4.0.

## Acceptance criteria

- The UI accurately distinguishes planned, discovered, previewable and downloadable sources.
- A user can inspect a map feature and understand which layer/source it came from.
- Layer visibility/order/opacity persist across restarts.
- At least one real source can be selectively acquired for a saved AOI with raw file, verified SHA-256 and provenance manifest.
- Raw and derived data remain separate, and previous acquisitions are retained.
- Source terms, attribution, CRS, date/edition and limitations are visible or explicitly marked unknown.
- Network failures, timeouts, oversized responses and invalid provider payloads fail safely.
- Existing tests and CLI workflows remain green; Windows executable build succeeds.
- No automatic third-party edits, paid services or BeamNG production changes are introduced.
