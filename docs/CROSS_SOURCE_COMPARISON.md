# Cross-source comparison

EarthDetail 0.3.0 includes a first conservative comparator for two GeoJSON FeatureCollections. It is intended to identify obvious geometry reuse and possible spatial correspondences for later human review.

## Command line

```powershell
earthdetail compare source-a.geojson source-b.geojson --report comparison.json
```

The optional `--threshold` parameter controls the minimum overlap ratio for polygon candidates (default 0.5). The `--max-distance-m` parameter controls approximate envelope separation for line/point candidates (default 12 m):

```powershell
earthdetail compare osm-buildings.geojson pnoa-candidates.geojson --threshold 0.65 --max-distance-m 15
```

By default the command prints a machine-readable JSON report. Use `--format markdown` for a readable report that can also be saved as a Markdown file: 

```powershell
earthdetail compare source-a.geojson source-b.geojson --format markdown --report comparison.md
```

The JSON report contains:
- **exact_matches**: identical geometry JSON and the same broad feature category;
- **possible_matches**: same broad category and either sufficient bounding-box overlap or, for zero-area line/point envelopes, sufficiently small approximate envelope separation. Each candidate includes the estimated envelope distance in metres;
- **left_only / right_only**: features without a paired match under these rules.

## Important limitations

- Both inputs must be valid WGS84 GeoJSON FeatureCollections. No CRS is inferred or transformed.
- Exact geometry means canonical JSON equality, not topological equality. Reversed ring order or different vertex density may prevent an exact match.
- Possible matches are based on bounding-box overlap, not polygon intersection. They are candidates only and must be inspected.
- Points and lines use approximate bounding-box envelope separation in metres (cosine-adjusted longitude approximation), not true point-to-line or line-to-line distance. The default maximum is 12 m. The desktop Source comparison tab exposes both thresholds as numeric controls; its defaults match the CLI.
- Feature categories are inferred conservatively from a small set of common tags. Different or missing tags can leave corresponding features unmatched.
- Pairing is one-to-one and greedy, not a global optimal conflation algorithm.
- An unmatched feature is not proof that the other source is incomplete; geometry, tagging, coverage and capture dates can differ.
- The comparator does not calculate accuracy, completeness, confidence or suitability for OSM import.

No source is modified. No external service is contacted. The report is analysis output, not an OSM changeset. Markdown output is a presentation of the same comparison result; it does not change the matching rules.


## Individual feature review

The desktop Source comparison tab also builds a validated inventory of individual features from source A and source B after a successful comparison. Each row retains its source side, feature ID (or a generated display ID), geometry type and properties. Select a row and send it to the Candidate review queue, assigning it to a saved project zone.

The queued item is still **proposed**. Its source label includes the comparison side and original filename. It is not automatically accepted, exported, uploaded to OSM or written back to either source. This is a deliberate bridge from source analysis to human review, not an automatic conflation or editing operation.
