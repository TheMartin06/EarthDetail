# EarthDetail — Registro Vivo de Progreso y Hoja de Ruta

**Rama activa:** `architecture/browser-first`  
**Referencias permanentes:** [PRODUCT_VISION.md](PRODUCT_VISION.md) · [AGENTS.md](../AGENTS.md) · [DATA_POLICY.md](DATA_POLICY.md)

Este documento mantiene el estado real y verificado de cada bloque de desarrollo, diferenciando estrictamente entre capacidades **implementadas y probadas**, **en curso** y **planificadas**.

---

## Estado por fases (P0–P4)

| Fase | Bloque | Estado | Verificación |
|---|---|---|---|
| **Visión** | `docs/PRODUCT_VISION.md` y `AGENTS.md` (API-first IA, segundo plano en 3 niveles, precisión geográfica, fotogrametría prioritaria, P1 funcional) | **Completado** | Revisión de coherencia (`e82ebc5`, `6d86f94`) |
| **P0** | Estabilización Web (`exportComparison`, índice espacial, puntos/líneas, RFC 7946, `job-model`, IndexedDB unificado, `style.css`, lockfile) | **Completado** | `npm test` (39/39), `npm run build` (`ebda53e`) |
| **P0** | Higiene crítica y seguridad Python (CLI `\n`, manifiestos/`zone_id`, XML DTD, escrituras atómicas, `updater.py`, `pnoa_raster.py`, `importorskip`) | **Completado** | `pytest -q` (276 pasados, 4 omitidos opcionales) (`ceda34e`) |
| **P1** | Fixtures de conformidad compartidos Python ↔ Web | **En curso** | `pytest` + `vitest` |
| **P1** | Persistencia robusta IndexedDB v3 + OPFS, multiproyecto, zonas acumulativas y multicapa independiente | **Pendiente** | Vitest + `tsc -b` + `vite build` |
| **P1** | Motor GIS real (IoU poligonal exacto, normalización semántica, SHA-256 Web Crypto, cola de trabajos con checkpoints/reanudación, cola de revisión humana) | **Pendiente** | Vitest + integración |
| **P1** | Interfaz web modular orientada a funcionalidad real | **Pendiente** | Vitest + `vite build` |
| **P2** | Conectores browser-first: PNOA WMS, OSM Overpass (+ conversor GeoJSON), Catastro INSPIRE WFS (Canarias + detección CORS), Overture STAC | **Pendiente** | Vitest (mocks HTTP/CORS) |
| **P3** | Extensión Chromium Manifest V3 (`extension/`) para OpenStreetMap (iD) y Rapid + bridge de mensajería seguro | **Pendiente** | Vitest (`extension/`) |
| **P4** | Capa de gobernanza e interfaz de adaptadores de IA vía API externa (costes, topes, consentimiento explícito, trazabilidad) | **Pendiente** | Vitest |
| **P4** | Fotogrametría etapas 1–2 reales en navegador (parser binario EXIF/GPS JPEG, análisis de solape/calidad, huellas de cámara en mapa, preparación SfM/MVS) | **Pendiente** | Vitest con binarios EXIF reales |

---

## Registro cronológico de hitos

### 2026-12-28 — Auditoría, visión permanente y cierre de P0
- Auditoría técnica completa de `web/`, `src/earthdetail/`, `tests/`, empaquetado y CI.
- Creación y refinamiento de `docs/PRODUCT_VISION.md` y `AGENTS.md` (`e82ebc5`, `6d86f94`).
- Reparación del build roto de `web/`, corrección del índice espacial y soporte de puntos/líneas, endurecimiento RFC 7946 y unificación de IndexedDB (`ebda53e`).
- Corrección de bugs críticos de CLI/manifiestos/seguridad/reproyección raster en `src/earthdetail/` (`ceda34e`).
