# Cross-source feature reconciliation

EarthDetail now has an initial, deliberately conservative reconciliation core in
`earthdetail.reconcile`.

## What it does

- Reads GeoJSON FeatureCollections without changing them.
- Lets the caller specify the source name, identifier property and identifier namespace.
- Retains feature ID, geometry type, original properties, source path and an adjacent sidecar manifest when present.
- Groups records only when the configured namespace and identifier value match across at least two distinct source names.

## What it does not do

- It does not infer that two buildings are identical from similar shapes or nearby coordinates.
- It does not merge or overwrite attributes.
- It does not choose a winning source.
- It does not treat an OSM ID, Overture ID or Catastro reference as interchangeable without an explicit, justified identifier mapping.
- It does not modify OSM or any input file.

## Why namespaces matter

The same string can occur in unrelated identifier systems. A value such as `12345`
must not match across sources unless both have been explicitly mapped to the same
identifier namespace. The namespace is supplied by the workflow, not guessed.

## Next steps

A later spatial candidate workflow can add geometry-based possible matches with
distance/overlap metrics and a mandatory review state. Those candidates must remain
separate from confirmed identifier matches and must never be auto-merged.
