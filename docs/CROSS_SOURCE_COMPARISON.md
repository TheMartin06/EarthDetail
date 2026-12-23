# Cross-source comparison

EarthDetail 0.2 adds a first conservative comparator for two GeoJSON FeatureCollections. It is intended to identify obvious geometry reuse and possible spatial correspondences for later human review.

## Command line

```powershell
earthdetail compare source-a.geojson source-b.geojson --report comparison.json
```

The optional `--threshold` parameter controls the minimum overlap ratio for possible matches (default 0.5):

```powershell
earthdetail compare osm-buildings.geojson pnoa-candidates.geojson --threshold 0.65
```

The JSON report contains:
- **exact_matches**: identical geometry JSON and the same broad feature category;
- **possible_matches**: same broad category and sufficient overlap between bounding boxes;
- **left_only / right_only**: features without a paired match under these rules.

## Important limitations

- Both inputs must be valid WGS84 GeoJSON FeatureCollections. No CRS is inferred or transformed.
- Exact geometry means canonical JSON equality, not topological equality. Reversed ring order or different vertex density may prevent an exact match.
- Possible matches are based on bounding-box overlap, not polygon intersection. They are candidates only and must be inspected.
- Points and lines with zero-area bounding boxes are not fuzzy matched in this initial implementation.
- Feature categories are inferred conservatively from a small set of common tags. Different or missing tags can leave corresponding features unmatched.
- Pairing is one-to-one and greedy, not a global optimal conflation algorithm.
- An unmatched feature is not proof that the other source is incomplete; geometry, tagging, coverage and capture dates can differ.
- The comparator does not calculate accuracy, completeness, confidence or suitability for OSM import.

No source is modified. No external service is contacted. The report is analysis output, not an OSM changeset.
