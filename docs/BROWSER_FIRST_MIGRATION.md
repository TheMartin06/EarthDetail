# EarthDetail — Browser-first migration plan

**Status:** architecture proposal and migration baseline  
**Branch:** `architecture/browser-first`  
**Starting point:** integration candidate `9ba65a0bc797233c6bc280fc99bfbd451d6ac172`  
**Product direction:** browser-first, local-first; desktop is not required.

## 1. Product decision

EarthDetail's primary product becomes a web application that runs in a modern browser and uses the user's own CPU, GPU, RAM and local storage wherever practical. A separate browser extension integrates EarthDetail with OpenStreetMap and Rapid.

A desktop executable is not a required part of the target architecture. The existing desktop application remains a useful reference implementation and a source of tested domain behaviour while capabilities are migrated. Do not delete it during the transition.

Cloud processing is optional, not a prerequisite. It may be offered later as an explicit fallback for workloads that exceed a device's capabilities. The first architecture must not require paid GPU servers or a permanent backend for core GIS processing.

## 2. Target experience

### EarthDetail Web
- Project and area-of-interest management, beginning with Azabal.
- Source discovery, acquisition, licence/attribution review and provenance.
- Interactive map, independent layers, comparison, feature inspection and review queue.
- Browser-local GIS processing and supported AI inference.
- 2D/3D inspection, point-cloud and mesh viewing, and browser-capable photogrammetry workflows.
- Durable local projects, resumable jobs and exports.

### EarthDetail Extension
- Chromium Manifest V3 initially (Chrome and Edge).
- Detect supported OSM and Rapid pages through explicit site adapters.
- Display EarthDetail vector overlays and a compact review panel in the editor.
- Select a proposal in the overlay and inspect its source, licence, confidence, geometry and history.
- Prepare edits for the host editor where its supported interfaces permit it.
- Never submit OSM changesets without an explicit user action and final review.

### Browser processing engine
- TypeScript for application orchestration and user-facing logic.
- Web Workers for CPU-heavy jobs and to keep the interface responsive.
- WebAssembly for portable, tested computational kernels where it provides value.
- WebGPU for compatible GPU workloads, with CPU/WASM fallback.
- IndexedDB for structured project/job metadata and OPFS for large local binary assets where supported.
- Incremental/chunked processing, memory budgets, cancellation, checkpoints and resumability.

## 3. Architectural shape

```text
EarthDetail Web (PWA-capable web application)
  ├── UI / map / project workspace / review queue
  ├── Browser Processing Engine
  │     ├── GIS and geometry workers
  │     ├── raster and vector IO workers
  │     ├── AI inference adapters (WebGPU, WASM fallback)
  │     └── photogrammetry pipeline (incremental, capability-gated)
  ├── Local Project Store (IndexedDB + OPFS)
  └── Extension Bridge (versioned, origin-checked protocol)
                ⇅
EarthDetail Browser Extension (Manifest V3)
  ├── OSM adapter
  ├── Rapid adapter
  ├── content-script overlay
  ├── side panel / review UI
  └── service worker and message router
                ⇅
OpenStreetMap / Rapid page

Optional later: remote job provider for explicitly opted-in workloads.
No mandatory processing server.
```

Important browser boundary: extension storage and the web application's origin storage are separate security contexts. Do not assume they can directly share IndexedDB or OPFS. Use a versioned, permission-scoped messaging bridge and transfer only the selected project/layer payloads or references that the extension can actually access.

## 4. What to preserve from the current codebase

The 0.4.0 candidate contains valuable domain behaviour and tests. Preserve these concepts and their semantics:

| Existing capability | Browser migration target |
|---|---|
| OSM discovery and read-only snapshots | TypeScript source adapter + shared validation fixtures |
| Catastro bounded WFS/GML acquisition | Browser-compatible fetch/parse path, subject to CORS; otherwise transparent user-mediated download/import |
| Overture discovery and GeoParquet | Browser-compatible metadata and bounded acquisition; evaluate range/streaming and parser support |
| PNOA WMS and catalogue discovery | Web map source adapter with request limits, cancellation and attribution |
| Local COG preview | Browser raster reader/renderer, tiled and windowed; preserve source immutability |
| CRS and WGS84 validation | Shared conformance fixtures; port critical kernels to TS/WASM |
| Geometry-part preservation | Shared test fixtures for multipart, rings and collections |
| Cross-source comparison | Deterministic browser worker module |
| Provenance manifests and SHA-256 | Shared schema and browser Web Crypto implementation |
| Human review queue | Web application local project store; approval remains explicit |
| PNOA WMS zoom refresh and local projection | Browser map rendering tests, including image resolution and alignment |
| Packaged GIS self-test | Browser capability/self-test page with CPU, WebGPU, WASM, storage and format checks |

Do not mechanically translate all Python files. First separate domain rules from desktop UI, network access and Python-only GIS dependencies. Keep Python tests as reference behaviour until equivalent browser tests exist.

## 5. Technology choices to validate with prototypes

These are candidates, not assumptions that every browser supports every feature:

- **Web app:** TypeScript + a maintainable web UI framework; choose after a small repository-level spike.
- **Map renderer:** evaluate MapLibre GL JS for vector/raster overlays and custom sources.
- **Geometry:** evaluate Turf.js for common operations and a Rust/WASM or other WASM kernel for expensive/precision-sensitive operations.
- **Raster:** evaluate browser-compatible COG/GeoTIFF readers and tiled/windowed rendering.
- **3D:** evaluate Three.js for meshes and point clouds; benchmark memory and level-of-detail.
- **AI:** evaluate ONNX Runtime Web or equivalent with WebGPU and WASM fallback; model choice must be validated on actual target hardware.
- **Photogrammetry:** prototype feature extraction, matching, camera estimation, sparse reconstruction and dense reconstruction as separate stages. Evaluate browser-native WebAssembly/WebGPU implementations and licenses. Do not claim desktop COLMAP parity until benchmarks prove it.
- **Persistence:** IndexedDB for records; OPFS for large assets where supported; exports remain user-controlled.

## 6. Photogrammetry: realistic browser-first scope

Photogrammetry is a first-class product capability, but browser feasibility must be demonstrated stage by stage:

1. Import multiple images and validate metadata.
2. Generate thumbnails and image-quality/overlap diagnostics.
3. Extract local features.
4. Match image pairs.
5. Estimate camera poses / sparse reconstruction.
6. Dense matching and depth maps.
7. Point-cloud and mesh generation.
8. Georeferencing using known control points/GNSS where available.
9. Texture, inspect and export.

Stages 1–5 are the first prototype target. Dense reconstruction and large textured meshes are capability-gated, chunked and benchmarked. Browser tab suspension, GPU limits, memory ceilings, thermal throttling and storage quotas must be handled. Persist checkpoints so a closed tab does not destroy completed work. Background execution after the browser is closed is not guaranteed; do not promise it.

A native helper or remote processing provider may be explored only as optional later accelerators, never as a hidden requirement.

## 7. Extension integration and safety

- Use Manifest V3 and minimum host permissions.
- Keep separate, versioned adapters for OSM and Rapid; do not couple to unstable DOM selectors without tests and fallbacks.
- Treat host page content and remote map data as untrusted input.
- Use explicit origin allowlists and message validation in the web-app/extension bridge.
- Do not inject arbitrary HTML or execute page-provided scripts.
- Do not scrape private account data or retain OSM credentials.
- No automatic OSM writes. Any future upload must be an explicit, visible, user-confirmed operation and comply with OSM policies and source licences.
- Preserve source, attribution, licence, date, checksum, processing steps, confidence and reviewer decision for every proposal.
- Distinguish OSM-compatible cartographic derivatives from independent 3D outputs; a 3D reconstruction is not automatically suitable for OSM.

## 8. Migration phases and acceptance gates

### Phase 0 — Architecture and inventory
- Map existing Python modules, UI boundaries, data schemas, tests and dependencies.
- Mark each capability as reusable as-is (specification/fixture), portable, replaceable, or desktop-only.
- Freeze feature expansion in the desktop shell except correctness fixes needed by the integration candidate.
- Acceptance: migration matrix and architecture decision records reviewed; no changes to main or release.

### Phase 1 — Web foundation
- Create web application shell, map workspace, project model, local persistence and capability diagnostics.
- Render a local sample GeoJSON layer and a bounded remote WMS layer.
- Acceptance: browser tests, offline reload of saved sample project, no backend required for this workflow.

### Phase 2 — Shared domain and GIS parity
- Port CRS/coordinate validation, multipart geometry handling, provenance manifests and review queue.
- Reuse fixtures from Python tests to prove equivalent behaviour.
- Acceptance: cross-runtime conformance tests for malformed coordinates, CRS, geometry collections, rings and provenance.

### Phase 3 — Data source adapters
- Add OSM, PNOA, Catastro and Overture in small increments, with CORS/provider limits and licence metadata explicit.
- Acceptance: Azabal pilot can load, inspect and compare at least one real source per adapter; failures are visible and recoverable.

### Phase 4 — Browser processing and AI
- Add worker queue, cancellation, checkpoints, WebGPU/WASM feature detection and model inference.
- Acceptance: benchmark on representative integrated and discrete GPUs; CPU fallback; UI remains responsive; no silent data loss.

### Phase 5 — Extension MVP
- Manifest V3, OSM and Rapid adapters, overlay, proposal inspector and safe bridge.
- Acceptance: extension displays a saved Azabal layer on both supported editors and never writes to OSM without explicit approval.

### Phase 6 — Browser photogrammetry
- Prototype and benchmark pipeline stages independently; add point-cloud/mesh viewer and georeferencing.
- Acceptance: documented limits and reproducible benchmark datasets; no unsupported precision claims.

## 9. Development and release rules

- Work on a dedicated browser-first branch; do not rewrite the existing integration branch in place.
- Keep PR #10 and its desktop hardening history intact for now.
- Do not modify `main`, merge pull requests, publish releases or deploy without explicit user approval.
- Do not claim browser capability until a working prototype and tests demonstrate it.
- Keep the application free-first and avoid mandatory paid services.
- Keep Azabal as the initial real-world validation area.
- Preserve human review, source licensing, provenance and raw-data immutability.

## 10. Immediate implementation order

1. Complete the codebase capability inventory.
2. Add a web application skeleton and local sample map as an isolated prototype.
3. Port the most valuable shared domain rules (WGS84/CRS validation, geometry parts, provenance).
4. Build a minimal local layer renderer and project persistence.
5. Only then add live data providers and the browser extension.

The first browser milestone is deliberately modest: open EarthDetail in Chrome, load a local Azabal GeoJSON layer, inspect it on a map, save the project locally, reload the page and see the same layer without any server or desktop process.
