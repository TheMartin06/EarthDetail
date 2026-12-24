# Independent map layer model

EarthDetail's map is moving from a single-file preview toward a multi-source workspace. The first step is a persistent layer catalogue, implemented in `earthdetail.layers`.

## What is stored

Each `LayerRecord` stores:
- a stable layer ID and display name;
- source type and original source path;
- visibility and opacity settings;
- display order;
- optional JSON metadata, such as provider, licence, acquisition date or manifest reference.

`LayerRegistry` stores these records in a project-local JSON file. It supports listing, upserting, visibility changes and removing a layer record. Writes use a temporary file, fsync and atomic replacement. Updating one ID preserves all other records.

## Data safety

The registry stores configuration and references only. It does not copy, rewrite or delete the referenced source file. Removing a layer removes its catalogue entry, not its underlying data. Raw source preservation and provenance manifests remain separate responsibilities.

## Current implementation boundary

This is the persistence/model foundation, not yet the finished graphical layer manager. The current Map viewer still loads one vector source at a time and uses its existing category checkboxes. A later UI change will connect independent source rows to this registry, add/remove individual sources and toggle them without replacing the other visible layers.

The registry does not imply support for arbitrary raster formats, reprojection, remote tile services, LiDAR rendering or 3D layers. Those require separate readers and rendering work.
