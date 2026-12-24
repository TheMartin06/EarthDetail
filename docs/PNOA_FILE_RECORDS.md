# CNIG PNOA file-record inspection

EarthDetail can inspect a single official CNIG `detalleArchivo?sec=...` record
over HTTPS and extract its published metadata:

- Product and filename.
- Catalogue date, scale and file size (where supplied).
- Format (COG, XML metadata or shapefile ZIP).
- Reference system and download unit.
- Canonical official detail-page URL.

Example:

```powershell
earthdetail pnoa inspect-record --record-id 11547121
```

This command is a metadata reader, not a bulk catalogue crawler. The record
identifier must come from an official CNIG search result or product page; the
tool does not guess identifiers. It enforces HTTPS, a bounded response size,
a timeout, a safe filename and a PNOA product identity check.

## Download boundary

The server-rendered detail record inspected by this connector does not expose a
stable public direct-download URL. EarthDetail therefore returns
`direct_download_url: null` and does not invent a URL from the record ID or
filename. The official detail page remains available to open manually.

The CNIG product distributes Máxima Actualidad mosaics as compressed COGs,
with associated XML metadata and shapefile ZIP. Each mosaic corresponds to an
official MTN25 sheet. The record's published date and size refer to that
specific file, not to the regional flight lot.

The catalogue currently contains many records and its product pages may show
only a subset. Resolving a discovered MTN25 polygon to its current per-file
record still requires the CNIG spatial search or a documented catalogue
interface. This metadata inspector is a safe building block for that next
step, not proof of complete coverage or a complete national inventory.

## Official sources

- Product: https://centrodedescargas.cnig.es/CentroDescargas/ortofoto-pnoa-maxima-actualidad
- Search by map: https://centrodedescargas.cnig.es/CentroDescargas/buscar-mapa
- Search guidance: https://centrodedescargas.cnig.es/CentroDescargas/resultados-busqueda
- Download FAQ: https://centrodedescargas.cnig.es/CentroDescargas/faqs
- Example official file record: https://centrodedescargas.cnig.es/CentroDescargas/detalleArchivo?sec=11547121
