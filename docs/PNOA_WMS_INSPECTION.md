# Official PNOA WMS service inspection

EarthDetail can make a small, read-only WMS GetCapabilities request to the
official IGN services listed on the PNOA portal:

- PNOA Máxima Actualidad: `https://www.ign.es/wms-inspire/pnoa-ma`
- PNOA Histórico / Anual: `https://www.ign.es/wms/pnoa-historico`

The desktop Source catalogue tab includes buttons to inspect each service.
The response is parsed for service title, WMS version and named layers.

## What this does and does not establish

A successful GetCapabilities response proves that the endpoint responded and
advertised the listed layers at the time of the request. It does **not** prove
that a particular zone has imagery, that the imagery is current for that zone,
or that a product can be downloaded as a source dataset. A later GetMap or
catalogue-footprint check is needed for spatial availability.

The official PNOA portal describes the Máxima Actualidad service as national
coverage, using Sentinel-2 at smaller scales and the latest PNOA orthophotos at
larger scales. It also documents historical, annual and LiDAR-derived imagery
in a separate service. EarthDetail does not infer a local acquisition date
from that general description.

The CNIG download centre states that its downloadable geographic information
is free to download under CC BY 4.0 with source attribution. Always verify the
terms of the specific product and service before storing or redistributing any
derived material.

This feature does not download imagery, alter source data, or write to OSM.
