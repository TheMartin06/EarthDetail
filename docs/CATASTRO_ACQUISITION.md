# Catastro INSPIRE acquisition

EarthDetail supports a bounded, read-only WFS GetFeature acquisition for the
public INSPIRE themes parcels, buildings and addresses. It stores the returned
GML unchanged and writes a SHA-256 provenance manifest alongside it.

## Install

```powershell
pip install -e ".[catastro]"
```

## Acquire a saved project zone

```powershell
earthdetail catastro download buildings --registry "$env:LOCALAPPDATA/EarthDetail/project/zones.json" --zone azabal --output data/raw/azabal-buildings.gml
```

The UTM zone is inferred from the centre longitude (Spain's supported ETRS89
zones 29N, 30N and 31N). It can be specified explicitly with `--epsg` if
necessary.

The connector:
- uses the official Catastro INSPIRE WFS endpoint for the selected theme;
- transforms the saved WGS84 AOI to the selected ETRS89 / UTM CRS using pyproj;
- enforces the published 4 km² per-request limit and requests at most 5,000 features;
- limits responses to 100 MiB and applies a bounded timeout;
- rejects XML DTD/entity declarations and WFS exception documents;
- refuses to overwrite an existing raw file;
- stores the raw GML response unchanged and writes a sidecar manifest with
  request URL, CRS, coverage, feature count and SHA-256.

## Service limitations and licence

Catastro's published WFS documentation specifies a maximum 4 km² BBOX and
5,000 features per request. A larger area must be split into smaller requests;
EarthDetail does not silently split it yet. The dataset is not complete for
all Spanish territories (the official service excludes the Basque Country and
Navarre). Service availability and returned coverage may vary.

The service metadata identifies CC BY 4.0 DG Catastro. The manifest records
this attribution, but always check the current service licence and terms before
redistributing data.

## Current status

The acquisition stores raw GML only. It does not yet convert Catastro GML into
a map-ready GeoJSON layer, merge it with Overture/OSM, or propose edits to OSM.
Those are separate, reviewable processing steps.


## Desktop workflow

Open the **Source catalogue** tab, choose a Catastro theme, select a saved
project zone and press **Download raw GML…**. The network request runs in a
background worker so the interface remains responsive. The result area shows
the local raw file, sidecar manifest, feature-member count and checksum.
The desktop stores files under the local EarthDetail project data directory,
inside `data/raw/catastro/<zone-id>/`.


## Prepare a map layer

After a raw acquisition has been downloaded, install the map conversion extra:

```powershell
pip install -e ".[catastro-map]"
earthdetail catastro export-geojson data/raw/azabal-buildings.gml --output data/processed/azabal-buildings.geojson
```

Conversion requires the original sidecar manifest and verifies its SHA-256
before reading the GML. The derivative inherits the source licence and
attribution and gets its own checksum manifest. It refuses to guess a missing
CRS or overwrite an existing output. The original GML is never modified.

In the desktop app, choose the same saved zone and theme, then press
**Prepare map layer**. The resulting GeoJSON path is shown in the source panel;
add it as a layer in the Map viewer. GeoPandas/pyogrio are optional and are not
yet bundled in the standalone Windows EXE.
