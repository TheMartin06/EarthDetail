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


---

## Long-term product direction — geospatial intelligence and reconstruction

> This section records the product vision agreed on 2026-12-24. It extends the roadmap without changing the committed 0.3.0 scope or acceptance criteria above.

EarthDetail is intended to become an independent, source-aware geospatial workspace for building the most complete practical representation of the real world that available data, technical resolution and reuse permissions allow. It is not intended to be only an OpenStreetMap editor or a file-import utility.

### Core experience

The map should become the central workspace:
- Display an aerial/orthophoto basemap where a suitable, legally usable service is available (PNOA/IGN is the initial Spain priority).
- Overlay independently switchable, clearly identified data layers.
- Let users inspect features, attributes, source, capture/update date, resolution, licence and confidence/provenance.
- Support navigation and work by cumulative areas of interest, starting with Azabal and expanding to other regions.
- Discover source coverage online and let users review metadata before selective downloads; retain raw source data unchanged alongside checksums and provenance manifests.

### Source families to investigate and integrate

Depending on regional coverage, technical access and licence/terms:
- Open mapping: OpenStreetMap and Overture Maps.
- Official imagery, elevation and point clouds: PNOA/IGN orthophotos, LiDAR and terrain products.
- Land and agricultural records: Catastro/INSPIRE, SIGPAC and relevant national or regional datasets.
- Other public or commercial datasets (for example road-network providers such as TomTom) only where access and reuse terms explicitly permit the intended use.
- Photogrammetry and other 3D sources or workflows where suitable imagery and permissions exist.

A source catalogue entry is not an implemented connector. The application must clearly distinguish planned sources, metadata discovery, working acquisition and processed outputs.

### Detail and evidence model

The long-term target includes roads and paths, buildings, parcels, walls and fences, drainage and culverts, street furniture and lighting, signs, vegetation, water features, terrain and 3D structures, where evidence exists.

Every feature or finding must distinguish:
- **Observed:** directly present in a source dataset.
- **Detected:** identified by an algorithm/model from imagery, LiDAR or other source material.
- **Inferred:** hypothesised from indirect evidence and not confirmed.

Never present a detection or inference as verified ground truth. Small or concealed objects (such as individual culverts) may not be resolvable in available imagery or point clouds; absence of evidence must not be treated as evidence of absence.

### Layer, provenance and safety principles

- Keep source datasets, derived EarthDetail layers and BeamNG-targeted outputs logically separate.
- Preserve source attribution, licence, acquisition date, coverage, CRS, resolution where known, processing history and checksums.
- Do not overwrite or silently merge original source data.
- Do not automatically publish edits to OpenStreetMap or other third-party datasets. Human review and each source community's import rules remain mandatory.
- Treat commercial data as restricted unless its terms explicitly allow the proposed storage, transformation, display and redistribution.
- Prefer free and open sources and avoid paid services as a project constraint, while documenting unavoidable coverage gaps.

### Future direction beyond 0.3.0

The following is a direction, not a promise that every capability will fit into a single release:
1. **Map workspace and basemaps:** aerial imagery, attribution, caching, layer controls and feature inspection.
2. **Automatic source discovery and acquisition:** coverage checks, metadata/licence review, selective downloads and repeatable provenance.
3. **Cross-source enrichment:** robust spatial matching, change/gap detection, confidence and human review.
4. **3D and detailed infrastructure:** LiDAR processing, terrain/building models and photogrammetry where technically feasible.
5. **BeamNG preparation:** export validated, appropriately licensed and simulator-useful layers through a documented, separate integration path.

Azabal is the first pilot area, not a geographic limitation. The architecture should remain reusable worldwide, with source availability and legal terms evaluated region by region.

### Relationship to version 0.3.0

Do not expand or destabilise the current 0.3.0 milestone to implement this entire vision. Finish its comparison, map-inspection and review objectives first. Use this addendum to guide architectural choices now and to shape subsequent milestones, especially making the map the primary workspace and treating data acquisition as a first-class workflow rather than relying on manual file imports.
