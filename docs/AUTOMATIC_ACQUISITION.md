# Automatic data acquisition

## Product direction

EarthDetail is intended to discover and acquire geospatial data from documented
online sources. Asking the user to find and download every dataset manually is
not the intended primary workflow. Manual import remains available for local,
specialist or privately supplied datasets.

## User workflow

1. Choose a place, draw an area of interest, or enter coordinates.
2. EarthDetail resolves the area and records its coordinate reference system.
3. Source discovery checks which catalogues, services and products cover that area.
4. The user sees availability, date/edition, resolution or scale, estimated size,
   provider, attribution and reuse terms before acquisition.
5. The user selects sources and starts a selective download.
6. EarthDetail stores raw files locally, calculates SHA-256, and writes a
   provenance manifest.
7. Processing creates derived datasets separately; raw source files remain
   unchanged.
8. Analysis compares sources and creates reviewable findings, not automatic edits.

## Source families in the first catalogue

The initial code catalogue is intentionally descriptive:

- OpenStreetMap: global vector features, accessed through documented read services
  or suitable extracts.
- PNOA orthophotos: Spain-wide aerial imagery products, with coverage and edition
  checked per area.
- PNOA LiDAR: point clouds and derived terrain/surface models; tile discovery
  must precede selective download.
- Catastro INSPIRE: cadastral parcels and building information.
- BTN: national topographic reference data.
- SIGPAC: agricultural parcel and land-use information.

The catalogue is not a claim that every service is currently reachable or that
every product has identical licensing. It does not contain guessed service URLs.

## Acquisition safety and reliability

- Never download a national dataset when only a small area is needed.
- Discover coverage first; download only intersecting tiles or clipped service
  responses where the provider permits it.
- Respect rate limits, terms of service, attribution and product-specific licences.
- Do not silently retry indefinitely; use bounded retries and clear diagnostics.
- Support resume or verified re-download for large files where practical.
- Verify content length when supplied and always calculate a local SHA-256.
- Store source metadata and exact acquisition time in a manifest.
- Never overwrite raw source data during reprojection, clipping or geometry repair.
- Keep credentials out of source control and avoid providers requiring paid access
  for the core workflow.
- Network failure must not make local datasets unusable.

## Architecture boundary

The source catalogue (earthdetail.sources) is metadata only. Real connectors
will implement separate discovery and download interfaces. Each connector must
return a structured availability record before any download can begin. A
connector must not mark a product as usable until the exact product terms and
coverage are known.

## Rollout sequence

1. Source catalogue and metadata model.
2. Area-of-interest model and CRS-safe geometry.
3. One small read-only connector with deterministic tests.
4. Coverage/availability display in the desktop app.
5. Selective, cancellable downloads with provenance manifests.
6. Additional providers, then comparison and map review.

## Current limitation

The current 0.1.0 desktop prototype validates local GeoJSON and writes reports.
It does not yet discover or download online datasets. The source catalogue added
in this phase is groundwork, not a working downloader.
