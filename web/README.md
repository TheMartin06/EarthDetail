# EarthDetail Web prototype

Browser-first, local-first web application prototype.

## Requirements

- Node.js 20 or newer
- npm

## Run locally

```bash
cd web
npm install
npm run dev
```

Open the local URL printed by Vite. No EarthDetail desktop installation or processing server is required.

## Current prototype scope

- Interactive Leaflet map centered on the Azabal pilot area.
- Clearly labelled synthetic example feature (not authoritative mapping data).
- GeoJSON FeatureCollection import with WGS84 coordinate validation.
- Independent visibility toggle for the example/imported layer.
- Local project persistence using IndexedDB.
- Browser capability indicator for WebGPU availability.

The basemap uses OpenStreetMap's public tile service and requires an internet connection. Imported GeoJSON and saved project data remain in the browser's local IndexedDB storage. This is an early prototype, not yet an offline-capable PWA.

## Checks

```bash
npm test
npm run build
```
