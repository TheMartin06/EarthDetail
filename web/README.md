# EarthDetail Web

Aplicación web **browser-first y local-first** de EarthDetail (ver [docs/PRODUCT_VISION.md](../docs/PRODUCT_VISION.md) y [docs/PROGRESS_LOG.md](../docs/PROGRESS_LOG.md)).

## Requisitos

- Node.js 20 o superior (recomendado Node 22)
- npm

## Ejecución local

```bash
cd web
npm ci
npm run dev
```

Abre la URL local mostrada por Vite. Las funciones GIS esenciales se ejecutan íntegramente en el navegador sin requerir Python, QGIS, Docker ni servidores propios de procesamiento.

## Alcance implementado y verificado

- **Multiproyecto, zonas acumulativas y multicapa:** almacenamiento local en IndexedDB v3 (`earthdetail-local`) con coordinación Web Locks, exportación/importación de proyectos en JSON y almacén binario inmutable OPFS (con fallback en memoria).
- **Visor GIS multicapa (`web/src/map/map-workspace.ts`):** mapa Leaflet en modo Canvas con capas vectoriales independientes (visibilidad, opacidad, orden y color), superposición de ortofotos PNOA WMS, encuadre de zona AOI, popups con procedencia/precisión y overlay de discrepancias.
- **Importación y análisis GIS fuera del hilo principal:** validación estricta RFC 7946 / WGS84 y métricas geodésicas/esféricas (longitud, perímetro, área descontando huecos) en Web Workers dedicados con cola de trabajos persistente (`LocalJobRunner`), progreso y cancelación.
- **Motor de comparación espacial exacto (`web/src/feature-comparison.ts`, `web/src/polygon-iou.ts`):** comparación de polígonos, líneas y puntos con índice espacial, **IoU exacto de polígonos 2D** (incluyendo edificios cóncavos en L, patios interiores/huecos y MultiPolygons) y correspondencia semántica opcional entre fuentes (OSM, Catastro, Overture).
- **Conectores browser-first (`web/src/sources/`):** PNOA WMS (Máxima Actualidad e Histórico + `GetCapabilities` con defensa DTD), OSM Overpass con conversor determinista a GeoJSON y SHA-256, Catastro INSPIRE WFS (incluyendo husos 28N–31N y Canarias `EPSG:4083`, límite de 4 km² y diagnóstico CORS honesto) y descubrimiento Overture STAC.
- **Cola de revisión humana obligatoria (`web/src/core/review-queue.ts`):** deduplicación determinista, trazabilidad completa (`_earthdetail` + precisión en 5 dimensiones), historial de decisiones (`proposed` / `accepted` / `rejected`), exportación exclusiva de aceptados y puente versionado `1.0.0` hacia la extensión MV3 (`extension/`) sin subida automática a OSM.
- **Fotogrametría etapas 1–2 (`web/src/photogrammetry/`):** lectura binaria pura en TypeScript de EXIF/GPS en fotografías JPEG, estimación de huellas en terreno, solape entre pares, diagnóstico previo a SfM y publicación de estaciones de cámara en el mapa.
- **Gobernanza de IA vía API externa (`web/src/ai/`):** adaptador desacoplado HTTPS con protección anti-SSRF, estimación de costes, topes de gasto, consentimiento explícito general y fotográfico, cancelación y trazabilidad completa (sin exigir modelos locales ni suscripciones de pago para las funciones GIS esenciales).
- **Diagnóstico honesto de hardware (`web/src/core/hardware.ts`):** detección real de núcleos CPU, RAM estimada, Web Workers, WASM, WebGL, WebGPU, IndexedDB, OPFS, Web Locks y cuota de almacenamiento.

## Verificación

```bash
npm test        # Vitest (72 tests unitarios y de conformidad)
npm run build   # tsc -b && vite build
```
