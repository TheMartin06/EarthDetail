# Map workspace

The local map viewer supports independent vector layers and optional PNOA backgrounds. The map is the main workspace: a resizable side panel keeps layer controls separate from the map canvas. The panel can be dragged narrower or wider with the splitter.

## Layer management

Each imported GeoJSON or saved OSM snapshot is registered in the project's
`layers.json` file. The registry stores the source path, layer name, visibility,
opacity and draw order. It does not copy, edit or delete the original source.

- Toggle visibility with the layer-list checkbox.
- The side panel contains layer management; the map canvas receives the remaining workspace width.
- Adjust the selected layer's opacity with the percentage slider.
- Move the selected layer up or down to change its draw order.
- Reload a layer from its original file.
- Use **Inspect source details** to view the source path, byte size, last modification time, SHA-256, layer settings and stored metadata.
- Use **Inspect individual elements** on a GeoJSON layer to open a read-only table with each feature ID, geometry type, attributes and adjacent sidecar manifest when available. The current feature table is limited to 10,000 features per file and includes a live search across feature IDs, geometry types, attributes and available manifest metadata. OSM JSON and other formats are not yet supported by this inspector. The hash identifies the current file; it does not prove licence or provenance.
- Remove a layer to detach it from the project; the source file remains intact.

Visibility, opacity and order persist across application restarts. Layer order
in the list is reflected in the map's z-order. Missing source files remain
registered and can be reattached/reloaded when available.

## PNOA background

Acquired Overture GeoParquet can be turned into a map layer directly from the map toolbar using **Prepare Overture GeoParquet layer…**. Select the raw extract and a new GeoJSON destination. EarthDetail verifies the sibling acquisition manifest and SHA-256, creates a separate derivative with inherited licence/attribution, then adds it as an independent layer. The conversion runs in a worker thread; the raw GeoParquet remains unchanged. This action requires the optional Overture map dependencies (bundled in Windows CI builds).

The map can also open a local PNOA GeoTIFF/COG with **Open local PNOA COG…**. EarthDetail reads a decimated preview (maximum 1600 px on the longest side), transforms the raster bounds to WGS84 and places the preview behind the vector layers. The original raster is never rewritten. The display stretch is visualisation-only and must not be used for analysis; the full-resolution COG remains the authoritative source. Files without a declared CRS are rejected rather than assigned a guessed position. This requires the optional `pnoa-raster` dependencies, bundled in Windows CI builds.

The PNOA WMS background is independent from vector layers. It can be saved as a
georeferenced PNG with a PGW world file and a provenance manifest. It remains
a bounded WMS image response rather than a full-resolution source download.

## Current limitations

The renderer aggregates geometry into one graphics item per layer to reduce
Qt scene overhead for dense buildings and roads. It is still intended for local
pilot-scale work, not a high-performance global GIS. It flattens multipart
geometry for display and does not yet expose full attribute tables, per-feature
styling, raster tile pyramids, or a spatial index. The Overture and Catastro connectors prepare provenance-verified map-ready
GeoJSON derivatives which can be added as independent layers. Full-resolution interactive COG viewing, tiled raster pyramids, raster band controls and per-feature attribute inspection remain future work.
