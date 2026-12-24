# PNOA product catalogue and coverage

EarthDetail now distinguishes the official PNOA imagery product families rather
than treating every image endpoint as the same dataset.

## Product families

| Product | Unit / format | Meaning in EarthDetail |
|---|---|---|
| Máxima Actualidad | MTN25 sheet / COG | Latest definitive mosaic; WMS/WMTS preview and CNIG download catalogue |
| Annual orthophotos | MTN25 sheet / COG (older editions may differ) | Historical comparison by flight year |
| Provisional orthophotos | 1:5,000 sheet / COG | Expedited or rapid provisional imagery; not definitive |
| Photogrammetric frames | Individual frame / ECW or COG | Source aerial frames, not a finished orthophoto |
| True orthophotos | Urban nucleus / COG | Selective urban coverage, not assumed in rural areas |

Official product descriptions:
- PNOA products for download: https://pnoa.ign.es/pnoa-imagen/productos-a-descarga
- PNOA catalogue and use cases: https://pnoa.ign.es/pnoa-imagen/catalogo-y-casos-de-uso
- Maximum-current orthophotos: https://pnoa.ign.es/pnoa-imagen/ortofotos-pnoa-maxima-actualidad
- CNIG maximum-current product: https://centrodedescargas.cnig.es/CentroDescargas/ortofoto-pnoa-maxima-actualidad
- CNIG annual orthophotos: https://centrodedescargas.cnig.es/CentroDescargas/catalogo.do?Serie=PNOAH
- CNIG provisional orthophotos: https://centrodedescargas.cnig.es/CentroDescargas/catalogo.do?Serie=PNOAP
- CNIG photogrammetric frames: https://centrodedescargas.cnig.es/CentroDescargas/catalogo.do?Serie=FPNOA

## Extremadura status snapshot

The official PNOA project status table consulted on 24 December 2026 lists the 2025 flight lots and their flight GSD. The Datos.gob.es record gives the mosaic creation dates, while CNIG release notices give the download publication dates:

- Extremadura Norte (EXT N): flight on 23 May 2025, 0.35 m flight GSD; definitive mosaic at 0.25 m pixel size, created February 2026 and published for download on 27 March 2026.
- Extremadura Sur (EXT S): flight on 24 May 2025, 0.35 m flight GSD; definitive mosaic at 0.25 m pixel size, created February 2026 and published for download on 9 April 2026.

Dataset metadata: https://datos.gob.es/es/catalogo/e0dat0002-ortofotos-pnoa-anual-de-2025-maxima-actualidad. This is regional flight-lot status, not a tile footprint. It does not establish
the exact capture date of every pixel in the mosaic, or which MTN25 sheet covers
a specific property or village. The 0.35 m value is the flight GSD; the 0.25 m
value is the delivered orthophoto pixel size. These are different measurements. Before acquisition, use the CNIG catalogue to
locate the intersecting MTN25 sheet and inspect its XML metadata and auxiliary
coverage polygons.

The official status page is:
https://pnoa.ign.es/pnoa-imagen/estado-del-proyecto

CNIG publication notices:
- Extremadura Norte and Murcia, 27 March 2026: https://centrodedescargas.cnig.es/CentroDescargas/novedades
- Extremadura Sur, 9 April 2026: https://centrodedescargas.cnig.es/CentroDescargas/novedades

## 2026 provisional updates

CNIG's 23 December 2026 notice reports new provisional 2026 imagery for
Galicia, País Vasco and La Rioja (expedited), and Castilla y León Oeste (rapid).
This does not mean Extremadura has a 2026 provisional update. A separate CNIG
notice from 26 January 2026 reported 2025 rapid provisional imagery for
Extremadura and Murcia.

Provisional imagery must remain labelled as provisional and must not silently
replace definitive Máxima Actualidad or annual mosaics.

## Current implementation boundary

Implemented:
- Product-level catalogue in EarthDetail.
- Dated regional status snapshot for Extremadura.
- PNOA WMS/WMTS capability inspection and bounded WMS image preview/cache.

Implemented groundwork:
- Automatic MTN25 sheet intersection is implemented when the official CNIG 2025 grid archive is supplied.
- Individual CNIG PNOA file records can now be inspected by their official record identifier to read filename, date, format, size, scale, CRS and download unit. This is metadata-only; it does not resolve a tile automatically.
- Direct automated COG download with resumable transfer and licence confirmation.
- Automatic matching between an MTN25 sheet and the correct current CNIG file record.
- Automated reading of the CNIG catalogue's changing file inventory and stable direct-download URLs.

Until the exact CNIG per-file records and download URLs are resolved, the application labels the PNOA product pages as search/catalogue access, not as a working direct-download connector. The
regional status snapshot is dated and should be refreshed from the official
status page before making a new acquisition decision.
