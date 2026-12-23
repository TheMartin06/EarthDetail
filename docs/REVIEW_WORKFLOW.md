# Candidate review workflow

EarthDetail 0.2 introduces a local, auditable review queue for candidate GeoJSON features. Use the Candidate review tab in the desktop app or the CLI commands below. It is deliberately separate from OSM and BeamNG.Earth.

## Desktop workflow

1. Open **Candidate review**.
2. Select **Import GeoJSON candidates…**, choose a FeatureCollection, assign a saved project zone and enter a source label.
3. Double-click a row to inspect its full properties, geometry and review history. Select a row and choose **Accept selected** or **Reject selected**. An optional note is recorded.
4. Choose **Export accepted…** to create a local GeoJSON containing accepted candidates only.

## CLI workflow

1. Prepare a GeoJSON FeatureCollection in WGS84 (EPSG:4326).
2. Import it with a stable zone ID and a short source label.
3. Inspect the proposed candidates and their properties.
4. Accept or reject each candidate with an optional reviewer note.
5. Export accepted candidates to a separate GeoJSON file.

Example:

```powershell
earthdetail review --queue .\earthdetail-project\review-queue.json import candidates.geojson --zone azabal-core --source pnoa-manual-digitising
earthdetail review --queue .\earthdetail-project\review-queue.json list
earthdetail review --queue .\earthdetail-project\review-queue.json decide 0123456789abcdefabcd accepted --note "Checked against source imagery"
earthdetail review --queue .\earthdetail-project\review-queue.json export .\earthdetail-project\exports\accepted.geojson
```

Candidate IDs are deterministic for the combination of zone, source label, geometry and properties. Re-importing the same candidate does not create a duplicate. The queue is stored as JSON and written atomically. Each candidate retains its initial proposed event and subsequent decision event.

## Safety and scope

- Importing creates a **proposed** candidate; it does not mark it as verified.
- Only proposed candidates can be decided. A decision is final in this initial version; changing it requires a deliberate future workflow rather than silently rewriting history.
- Export includes accepted candidates only and adds EarthDetail review metadata.
- Rejected and undecided candidates are never exported.
- Export is a local GeoJSON file only. It is not an OSM changeset and is never uploaded automatically.
- Human acceptance is not proof of legal suitability, source licence compatibility or OSM import approval. Those checks remain separate.
- The queue does not yet compare sources, detect duplicates across datasets, or edit geometry.
