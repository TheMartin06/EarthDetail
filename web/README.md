# EarthDetail Web

Browser-first, local-first web application for EarthDetail (see [docs/PRODUCT_VISION.md](../docs/PRODUCT_VISION.md)).

## Requirements

- Node.js 20 or newer
- npm

## Run locally

```bash
cd web
npm ci
npm run dev
```

Open the local URL printed by Vite. No EarthDetail desktop installation or processing server is required.

## Current implemented scope

- Interactive Leaflet canvas map centered on the Azabal pilot area (`EPSG:4326`), with read-only OpenStreetMap basemap tiles.
- Clearly labelled synthetic example feature (replaced dynamically when importing local data).
- Off-thread GeoJSON `FeatureCollection` import and strict RFC 7946 / WGS84 validation in a Web Worker (100 MiB initial cap).
- Off-thread chunked geometry analysis (geodesic length/perimeter, spherical area minus holes, vertex counts) via `LocalJobRunner` with cancellation and IndexedDB job persistence.
- Off-thread two-layer spatial comparison (polygons, lines and points) with map discrepancy overlay and GeoJSON discrepancy export preserving `_earthdetail` provenance.
- Local project persistence in IndexedDB (`earthdetail-local`) with shared connection management.
- Runtime hardware diagnostics for Web Workers, WebAssembly, IndexedDB and WebGPU adapter availability (CPU/Workers are currently active; WASM and WebGPU kernels are planned in subsequent phases).

## Checks

```bash
npm test
npm run build
```
