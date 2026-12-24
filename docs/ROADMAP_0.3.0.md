# EarthDetail 0.3.0 — Visual comparison and review

## Goal

Make cross-source comparison actionable for a human reviewer. Version 0.2.0 can calculate exact matches, possible spatial candidates and unmatched features, but its desktop output is currently a raw JSON report. Version 0.3.0 should make those results easier to understand, inspect and preserve without claiming that approximate matches are true equivalences.

## Scope and priorities

### P0 — Comparison results that people can review
- Replace the raw JSON-only presentation with a readable summary.
- Separate exact matches, possible candidates, left-only and right-only features.
- Show match IDs, overlap ratio and approximate envelope distance where available.
- Explain why a pair was classified as a candidate.
- Make the limitations visible beside the results.
- Export the comparison report from the desktop UI to a user-selected file.
- Keep the existing CLI JSON output backward compatible.

### P1 — Link comparison to the map
- Select a comparison row and inspect the corresponding source feature IDs.
- Add a safe way to open/zoom the relevant source geometry in the map viewer.
- Clearly distinguish source A from source B.
- Never treat a possible match as an accepted candidate automatically.

### P1 — Review workflow improvements
- Make it easier to transfer a reviewed feature into Candidate review without losing source provenance.
- Preserve reviewer decisions and notes.
- Add filters for match class and feature category if supported by available properties.

### P2 — Localization foundation
- Inventory user-facing strings.
- Establish translation keys/resources and CI checks.
- Keep English as fallback and prepare Spanish.
- Full Spanish/English interface and language selector are targeted for 0.4.x, not a promise for the first 0.3.0 build.

### P2 — Map viewer usability
- Improve empty-state guidance and layer/source labels.
- Show the loaded dataset name and feature counts.
- Make CRS expectations explicit and prevent silent misinterpretation.

## Non-goals for 0.3.0

- Automatic uploads or edits to OpenStreetMap.
- Automatic acceptance of comparison candidates.
- Full PNOA orthophoto or LiDAR download pipeline.
- Deep modification of BeamNG.Earth.
- Paid APIs or services.
- Broad feature expansion unrelated to comparison and review.

## Acceptance criteria

- Comparison results are understandable without reading raw JSON.
- Every possible match is clearly marked as unverified.
- Reports can be saved locally and retain the same data as the CLI JSON output.
- Existing CLI comparison behavior remains compatible.
- Tests cover empty inputs, exact matches, possible matches, unmatched features, missing optional distances and report escaping.
- No source data is modified and no network request is made by local comparison.
- Windows CI tests and build pass before any 0.3.0 release.

## Delivery sequence

1. Add a reusable human-readable report renderer and unit tests.
2. Integrate the renderer and report export into the desktop comparison tab.
3. Improve result selection and map inspection.
4. Add localization infrastructure only after the comparison UX is stable.
5. Run regression tests, Windows build and manual acceptance before tagging a release.

Version 0.3.0 remains unreleased until these acceptance criteria are met.
