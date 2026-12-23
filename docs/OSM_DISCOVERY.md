# Read-only OpenStreetMap discovery

EarthDetail includes a deliberately small Overpass client for checking which
OSM feature families are already represented inside a project zone.

## CLI

Use a small WGS84 bounding box in west, south, east, north order:

```powershell
earthdetail osm inspect -6.32 40.28 -6.28 40.32
```

The command prints the OSM data timestamp when supplied by the server, element
counts, coarse feature-family counts and OSM attribution. It does not write
files, change OSM, or claim that a missing object is an error.

A different compatible Overpass endpoint can be supplied explicitly:

```powershell
earthdetail osm inspect -6.32 40.28 -6.28 40.32 --endpoint https://example.org/api/interpreter
```

## Safeguards and limitations

- HTTPS endpoints only; a descriptive EarthDetail User-Agent is sent.
- Interactive bounding boxes are limited to 0.05 square degrees.
- Requests have a bounded timeout and responses are capped at 20 MiB.
- HTTP errors are surfaced; the client does not retry in a loop.
- The result is a snapshot from the selected Overpass instance, not a guarantee
  of the newest OSM state.
- Counts are diagnostic summaries, not completeness scores or quality judgements.
- OSM data is © OpenStreetMap contributors and is available under the ODbL.
  Preserve attribution and review ODbL obligations before redistributing
  derived databases or extracts.
- Public Overpass servers are shared infrastructure. Keep requests occasional,
  small and sequential; for frequent or large-scale use, use suitable regional
  extracts or operate an appropriately provisioned instance.

This connector is read-only. It does not upload, edit, or propose changes to OSM.
It is also not a PNOA, Catastro, BTN or SIGPAC coverage checker.
