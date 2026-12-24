# Catastro INSPIRE WFS discovery

EarthDetail now has a read-only GetCapabilities inspector for the three official INSPIRE themes:

| Theme | Official endpoint |
|---|---|
| Cadastral parcels (CP) | https://ovc.catastro.meh.es/INSPIRE/wfsCP.aspx |
| Addresses (AD) | https://ovc.catastro.meh.es/INSPIRE/wfsAD.aspx |
| Buildings (BU) | https://ovc.catastro.meh.es/INSPIRE/wfsBU.aspx |

The first implementation discovers service version, advertised feature types, operations and GML-like output formats. It does not download features, prove coverage for a saved zone, or imply that arbitrary WFS queries are safe.

## Limits and safeguards

- Catastro publishes WMS for visualisation and WFS/ATOM for download. These are separate workflows; a WMS response is not a vector source dataset.
- Official Buildings WFS documentation describes extent and feature-count limits (historically 4 km² and 5,000 features). Do not assume identical limits for parcels and addresses.
- Runtime GetCapabilities is the current advertised contract. Older technical guides still require confirmation against live service metadata before implementing GetFeature.
- A future acquisition adapter must transform the saved WGS84 AOI into the service CRS explicitly, enforce verified area/feature caps, handle paging or fail clearly, preserve the original GML response, and record exact request and checksum.
- The national Catastro INSPIRE coverage is described as excluding the Basque Country and Navarre.
- Cadastral geometry is reference information, not guaranteed ground truth for current physical conditions.
- Never request protected ownership or personal data. This adapter is restricted to public INSPIRE cartography metadata.

API: earthdetail.catastro.inspect_catastro_wfs("buildings"), or "parcels" / "addresses". Requests time out and responses are capped at 5 MiB. Unit tests use fixtures and never contact Catastro.

## Licensing

The Spanish public-data catalogue lists the WFS cadastral-parcel service under Creative Commons Attribution 4.0. Check current product-specific terms and attribution before redistribution; do not infer identical terms for every Catastro product from the CP entry.
