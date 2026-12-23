# Areas of interest

EarthDetail's first area-of-interest model uses WGS84 longitude/latitude
(EPSG:4326) bounding boxes. It is intentionally small and dependency-free so
the desktop application can use it before optional GIS libraries are installed.

## Rules

- Bounds are ordered west, south, east, north.
- Longitude is limited to -180 through 180; latitude to -90 through 90.
- Zero-area and inverted bounds are rejected.
- Antimeridian-crossing bounds are not yet supported and must be split into
  separate areas by a future UI/workflow.
- Edge-touching boxes count as intersecting for adjacency checks, but their
  intersection has no positive-area rectangle.
- Metric measurements and buffer operations must use an appropriate projected
  CRS. Do not measure distances or areas directly in EPSG:4326 degrees.

## Current scope

The model supports naming an area, serializing its bounds, testing rectangle
intersection and obtaining positive-area rectangular overlap. It is not yet a
polygon drawing tool, geocoder, tile coverage service or source downloader.
