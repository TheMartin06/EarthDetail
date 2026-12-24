# EarthDetail desktop user guide

## 1. What this version does

EarthDetail 0.3.0 is an early development preview for multi-source geospatial inspection and human-reviewed candidate management. It can:
- keep a cumulative list of project zones;
- query a small saved zone against the public Overpass API in read-only mode;
- save an OSM JSON snapshot and a provenance manifest when you explicitly approve it;
- inspect the layer metadata advertised by two official IGN PNOA WMS services;
- validate a local GeoJSON file and save a Markdown report;
- display local GeoJSON or a previously saved OSM JSON snapshot in the Map viewer, with an optional bounded PNOA WMS image background;\n- import GeoJSON candidates into a persistent review queue, record accept/reject decisions, and export accepted features only.

It can request a bounded PNOA WMS image for display beneath local vectors; this is a temporary map-view image, not a raw orthophoto download or an archived source dataset. It does **not** yet download PNOA LiDAR, compare OSM with Catastro, edit geometries, write changes to OSM, or inject data into BeamNG.Earth. The map is not yet a full GIS editor.

## 2. Install and launch

For the Windows preview, download `EarthDetail-Windows-x64.exe` from the GitHub Release assets and run it. No Python installation is needed. Windows may show a SmartScreen warning because early preview builds are not code-signed; only run a file obtained from the official EarthDetail repository release.

The application stores its local project under:
- Windows: `%LOCALAPPDATA%\EarthDetail\project\`
- Linux: `$XDG_DATA_HOME/EarthDetail/project/` (or `~/.local/share/EarthDetail/project/`)

The project folder is separate from the application executable. Keep it when updating the app: it contains your zone registry and saved raw data.

## 3. Project zones

Open **Project zones** and choose **Add / update zone…**. Enter:
- a stable ID such as `azabal-core`;
- a readable name;
- west, south, east, north in decimal degrees, in that order.

Coordinates use WGS84 / EPSG:4326. Longitudes range from -180 to 180 and latitudes from -90 to 90. The current interactive Overpass query has a small-area safety limit. Updating a zone preserves all other zone records.

## 4. OSM discovery and snapshots

Open **OSM discovery**, choose a saved zone and click **Query selected zone**. The query retrieves a bounded sample of OSM buildings, roads, paths and water features. The counts are an inventory of matching OSM objects, not a completeness score, accuracy score or independent validation.

After a successful query, EarthDetail asks whether to save the response. Choose Yes to write:
- the raw Overpass JSON response under `project/data/raw/osm/`;
- a companion `.manifest.json` with provider, licence, attribution, acquisition date, CRS, coverage and SHA-256 checksum.

Saving is local. EarthDetail does not upload anything to OSM. The snapshot records the Overpass response as received; it is not a curated or deduplicated GIS dataset.

## 5. Source catalogue and PNOA WMS inspection

The source table is a catalogue of source families and their current integration state. A row marked catalogue-only is not yet a working downloader.

The PNOA buttons request WMS GetCapabilities metadata from the IGN service. They show the service title, version and named layers. This is **not** a check that a particular zone is covered by imagery, nor does it download pixels. Historical layer names often represent years; availability, resolution, licence and actual spatial coverage still need to be checked before use.

## 6. Map viewer

The Map viewer supports two local vector inputs:
- **Open GeoJSON…** — Feature, FeatureCollection or geometry JSON with WGS84 longitude/latitude coordinates;
- **Open OSM snapshot…** — a JSON snapshot previously saved by the OSM discovery tab.

Use **Load PNOA background…** to request a bounded image from the official PNOA Máxima Actualidad WMS. Choose a saved project zone. EarthDetail first inspects live WMS capabilities and lets you select one of the service's advertised named layers. If no zones exist, enter a WGS84 extent in west,south,east,north order. The request runs in a background worker, is limited to 1600 × 1000 pixels and 30 MiB, and is displayed beneath vector layers. Loading local vector data preserves the background. **Clear map** removes both the view layers and the temporary background; it never deletes source files. The image is visual context only, not a raw orthophoto download or an archived dataset.

Use the mouse wheel to zoom, drag with the left mouse button to pan, and **Zoom to data** to fit the loaded features. Use the source-layer list to add multiple GeoJSON/OSM inputs, toggle each layer independently, reload a selected layer from its original file, or detach its entry from the project. Detaching never deletes the source file. Available project layers are restored when the application starts. **Clear map** clears the current display but retains the saved layer catalogue and all source files. The viewer remains read-only: it does not provide vertex editing, snapping, measurement, automatic zone extents, coordinate transforms, LiDAR rendering or offline imagery caching. Per-layer opacity and ordering are not yet exposed as graphical controls. If a GeoJSON uses projected coordinates (for example EPSG:25829), reproject it to EPSG:4326 before opening it. The viewer does not yet read CRS metadata or transform coordinates automatically.

## 7. GeoJSON QA

Open **GeoJSON QA**, choose a local GeoJSON file and select **Validate selected file**. The source is not modified. Use **Save report…** to export the validation findings as Markdown. This validator checks basic GeoJSON structure; it is not a complete OGC conformance validator or a guarantee of geographic correctness.

## 8. Source comparison

Open **Source comparison**, choose two local GeoJSON FeatureCollections in WGS84, and select **Compare sources**. The report separates exact geometry matches, possible spatial candidates and features present in only one source. Possible candidates are screening results only; inspect the original data before deciding whether two features represent the same real-world object. Select **Save comparison report…** to export the readable Markdown report. Use **Preview both sources on map** to draw source A in orange and source B in blue. The overlay is a simplified visual inspection aid. After a successful comparison, the feature inventory lists each feature from A and B separately. If you change either source file, previous comparison results and the inventory are cleared so that stale features cannot accidentally be reviewed. Select a row and choose **Highlight selected feature on map** to draw that individual feature in yellow over the source layers. This action loads both comparison sources into the preview automatically, so you do not need to press **Preview both sources on map** first. Then choose **Add selected feature to review queue…** to create a proposed candidate in a chosen project zone. The source filename and side are retained in the source label. The queue also records the absolute source path and SHA-256. If a matching sidecar manifest exists beside the source (`dataset.geojson` → `dataset.manifest.json`), EarthDetail validates it and verifies its checksum before import, then preserves its provider, product, licence, attribution and acquisition metadata through review and accepted export. A missing manifest does not block review, but its provenance fields remain unknown; a checksum mismatch blocks the import. This does not accept the candidate, export it, or alter either input dataset.

The command line offers the same comparison in JSON (the default, suitable for scripts) or Markdown:

```powershell
earthdetail compare source-a.geojson source-b.geojson
earthdetail compare source-a.geojson source-b.geojson --format markdown --report comparison.md
```

The comparator uses geometry fingerprints and bounding-box screening, not full topology, semantic matching or exact geodesic distance. It does not modify either source, accept candidates or create an OSM changeset. See [CROSS_SOURCE_COMPARISON.md](CROSS_SOURCE_COMPARISON.md).

## 9. Candidate review queue

The Candidate review tab provides the graphical queue workflow. You can import a complete GeoJSON FeatureCollection, assign it to a saved project zone and enter a source label, or send one selected feature from the Source comparison inventory directly into the queue. Select candidates and accept or reject them only after inspection. The queue is stored locally in the project folder. Open a candidate's details to inspect its retained source path, SHA-256 and manifest metadata alongside its geometry and review history. Use the status selector and source-text filter above the queue to narrow large review sets; the counters continue to show totals for the complete queue. This is a review interface, not yet a graphical digitising or vertex-editing tool. The same operations are also available through the CLI:

```powershell
earthdetail review --queue .\earthdetail-project\review-queue.json import candidates.geojson --zone azabal-core --source pnoa-manual-digitising
earthdetail review --queue .\earthdetail-project\review-queue.json list
earthdetail review --queue .\earthdetail-project\review-queue.json decide CANDIDATE_ID accepted --note "Checked against source"
earthdetail review --queue .\earthdetail-project\review-queue.json export .\earthdetail-project\exports\accepted.geojson
```

Replace `CANDIDATE_ID` with the ID shown by the list command. Import creates proposed candidates only. Each candidate can receive one final decision (accepted or rejected), and the queue records the decision timestamp and optional note. Re-importing the same feature with the same zone and source label is deduplicated.

The export contains accepted candidates only. It is a local GeoJSON file, not an OSM changeset; EarthDetail does not upload it or change BeamNG.Earth. Acceptance in EarthDetail does not replace licence checks, source validation or OSM community import review. See [REVIEW_WORKFLOW.md](REVIEW_WORKFLOW.md).

## 10. Updates and data safety

Use **Check for updates** to check for a stable GitHub Release. If a newer release is found, the app asks before downloading. The updater verifies the file size, SHA-256 digest and Windows executable header before staging it. Close and reopen EarthDetail to hand off to the staged version.

Keep backups of the local project directory. Do not edit the raw snapshot files by hand. No automatic OSM upload is available. Any future OSM export must remain a separate human-reviewed workflow and comply with the applicable source licences and OSM community process.

## 11. Known limitations

- Windows desktop is the primary packaged target.
- The optional PNOA background is a bounded WMS display image; other vector datasets must be loaded locally, and imagery is not cached as a raw source dataset.
- The map viewer expects WGS84 coordinates and displays simplified feature geometry.
- OSM discovery is bounded and subject to public Overpass availability and fair-use limits.
- PNOA integration inspects service metadata and can display a bounded WMS image; it does not yet download/archive source orthophotos or LiDAR.
- Catastro, LiDAR, BTN and SIGPAC connectors are not implemented yet.
- No direct editing or export to OSM / BeamNG.Earth is implemented.

## 12. Reporting a problem

When reporting a problem, include the EarthDetail version, the tab and action involved, the full error text, and (if possible) a screenshot. Do not attach API keys, passwords or restricted source datasets.
