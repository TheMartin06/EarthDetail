# Official MTN25 sheet discovery

EarthDetail can intersect a saved project zone with the official CNIG 2025
cartographic grid archive and return the actual MTN25 polygons and attributes.
It does not calculate sheet numbers from a coordinate formula.

## Obtain the reference grid

Download **Cuadrículas cartográficas MTN25 y MTN50** from the CNIG product page:

- Product: https://centrodedescargas.cnig.es/CentroDescargas/cuadriculas-cartograficas-mtn25-mtn50
- File detail: https://centrodedescargas.cnig.es/CentroDescargas/detalleArchivo?sec=9000003
- Published archive: `CUADRICULAS.ZIP` (2025), approximately 0.66 MB.

The product contains official and current cartographic grids. They are not
interchangeable: the official grid may differ from the current frames used for
downloadable map sheets. For PNOA Máxima Actualidad, use the current MTN25
grid layer and inspect its source attributes.

## Run discovery

Install the optional GIS dependencies:

```powershell
pip install -e ".[mtn-grid]"
```

Then run:

```powershell
earthdetail pnoa sheets --registry "$env:LOCALAPPDATA/EarthDetail/project/zones.json" --zone azabal --grid "C:\data\CUADRICULAS.ZIP" --output "C:\data\azabal-mtn25-sheets.geojson"
```

If the ZIP contains multiple MTN25 shapefiles, specify the exact current
MTN25 member name with `--layer`. EarthDetail refuses to silently select
between current and official grid variants.

The result includes:
- Every source grid polygon intersecting the saved WGS84 project bounding box.
- The original source attributes (sheet number/name fields are not guessed).
- A separate GeoJSON derivative and SHA-256 provenance manifest.
- The source grid archive remains unchanged.

The desktop Sources workspace has an **Intersect official CNIG grid…** action.
It asks for the downloaded archive and the saved project zone, then runs the
intersection in a worker thread.

## What this does not yet do

The current release resolves sheet polygons and source identifiers from the
reference grid, but it does not yet resolve each PNOA COG/XML/ZIP download
record or its signed/download URL automatically. CNIG's product catalogue
reports 13,077 PNOA Máxima Actualidad files and supports coordinate/sheet
search. The follow-on connector must query those current catalogue records,
match the discovered sheet identifier, and show file date, pixel size, file
size, licence and download URL before starting any transfer.

CNIG states that each PNOA Máxima Actualidad mosaic covers an MTN25 sheet and
is accompanied by XML metadata and a shapefile describing the per-pixel source
date and geometric resolution. The product is distributed as COG, XML and
shapefile ZIP; source conditions require CNIG attribution and acceptance of
the current use terms.

Sources:
- https://centrodedescargas.cnig.es/CentroDescargas/ortofoto-pnoa-maxima-actualidad
- https://centrodedescargas.cnig.es/CentroDescargas/detalleArchivo?sec=9000003
