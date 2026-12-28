# EarthDetail — Registro Vivo de Progreso y Hoja de Ruta

**Rama activa:** `architecture/browser-first`  
**Referencias permanentes:** [PRODUCT_VISION.md](PRODUCT_VISION.md) · [AGENTS.md](../AGENTS.md) · [DATA_POLICY.md](DATA_POLICY.md)

Este documento mantiene el estado real y verificado de cada bloque de desarrollo, diferenciando estrictamente entre capacidades **implementadas y probadas**, **en curso** y **planificadas**.

---

## Estado por fases (P0–P4)

| Fase | Bloque | Estado | Verificación |
|---|---|---|---|
| **Visión** | `docs/PRODUCT_VISION.md` y `AGENTS.md` (API-first IA, segundo plano en 3 niveles, precisión geográfica en 5 dimensiones, fotogrametría estratégica, P1 funcional) | **Completado** | Revisión de coherencia (`e82ebc5`, `6d86f94`) |
| **P0** | Estabilización Web (`exportComparison`, índice espacial, puntos/líneas, RFC 7946, `job-model`, IndexedDB unificado, `style.css`, lockfile) | **Completado** | `npm test`, `npm run build` (`ebda53e`) |
| **P0** | Higiene crítica y seguridad Python (CLI `\n`, manifiestos/`zone_id`, XML DTD, escrituras atómicas, `updater.py`, `pnoa_raster.py`, `importorskip`) | **Completado** | `pytest -q` (276 pasados, 4 omitidos opcionales) (`ceda34e`) |
| **P1** | Fixtures de conformidad compartidos Python ↔ Web (`fixtures/conformance/geojson-conformance.json`) | **Completado** | `pytest tests/test_conformance.py` (9/9) + `vitest` (9/9) (`0a9f30e`) |
| **P1** | Dominio núcleo, SHA-256 Web Crypto, detección honesta de hardware, IndexedDB v3 + OPFS, multiproyecto, zonas acumulativas, Web Locks, cola de revisión humana | **Completado** | `vitest` + `tsc -b && vite build` (`5b7c159`) |
| **P1** | Motor GIS real: IoU exacto de polígonos 2D (polígonos cóncavos, patios interiores y MultiPolygon con proyección local centrada) + filtro semántico opcional entre fuentes | **Completado** | `vitest` (72/72) + `tsc -b && vite build` (`9f98981`) |
| **P1** | Espacio de trabajo Web modular de 7 pestañas (`Capas y Zonas`, `Fuentes`, `Comparar`, `Revisión`, `3D/Fotos`, `IA APIs`, `Trabajos y Equipo`), gestor multicapa y puente hacia extensión | **Completado** | `vitest` + `tsc -b && vite build` (`0f48bb8`) |
| **P2** | Conectores browser-first: PNOA WMS (Máxima Actualidad e Histórico + GetCapabilities con defensa DTD), OSM Overpass (+ conversor GeoJSON + SHA-256), Catastro INSPIRE WFS (Canarias `EPSG:4083` + detección honesta CORS), Overture STAC + normalización semántica | **Completado** | `vitest` (`web/tests/sources.test.ts`) (`b0858d6`) |
| **P3** | Extensión Chromium Manifest V3 (`extension/`) de solo lectura para OpenStreetMap (iD) y Rapid: validación estricta de origen y esquema `_earthdetail`, `autoUploadAllowed: false`, Shadow DOM sin XSS, CI integrado | **Completado** | `npm --prefix extension test` (6/6) + `npm --prefix extension run build` (`71c17b2`) |
| **P4** | Gobernanza de IA vía API externa (`AIProviderAdapter`, `AIGovernanceRunner`, `GenericVisionAPIAdapter` anti-SSRF con consentimiento explícito, consentimiento fotográfico, estimación de coste, topes y trazabilidad) | **Completado (base)** | `vitest` (`web/tests/ai-governance.test.ts`) (`5b1244c`) |
| **P4** | Fotogrametría etapas 1–2 reales en navegador (parser binario JPEG/EXIF/GPS, huellas en terreno, solape entre pares Haversine, diagnóstico previo SfM y capa de estaciones de cámara WGS84) | **Completado (etapas 1–2)** | `vitest` (`web/tests/photogrammetry.test.ts`) (`5b1244c`) |

---

## Próximos hitos planificados (siguientes ciclos)

1. **P2 Avanzado — Fuentes y rendimiento geoespacial:**
   - Lectura progresiva en navegador de GeoParquet (Overture Maps) con HTTP Range Requests y Web Workers.
   - Evaluación e integración de visor WebGL (`MapLibre GL JS`) para renderizado de decenas de miles de geometrías manteniendo fallback Canvas.
   - Soporte de importación/inspección de MDT / LiDAR / ortofotos locales (GeoTIFF/COG vía lectura parcial).
2. **P3 Avanzado — Integración extendida y pruebas E2E:**
   - Pruebas end-to-end automatizadas con Playwright cubriendo el flujo completo en navegador (importar → comparar → revisar → aprobar → puente extensión).
   - Validación de compatibilidad de licencias por fuente antes de transferir propuestas hacia OSM.
3. **P4 Avanzado — Fotogrametría etapas 3–8 y adaptadores IA específicos:**
   - Etapas 3–8 de fotogrametría (emparejamiento de rasgos, Structure from Motion, nubes de puntos, visor 3D WebGL/WebGPU con medición métrica, georreferenciación y exportación) evaluando qué fases corren localmente vía WASM/WebGPU y cuáles requieren procesamiento externo opcional.
   - Adaptadores concretos adicionales para proveedores IA externos (OpenAI-compatible / Gemini / proveedores gratuitos con cuota) manteniendo desacoplamiento total, cero costes por defecto y consentimiento explícito.
4. **Higiene Python restante:**
   - Limpieza gradual de deuda histórica de `ruff` en archivos Python previos no modificados y alineación de fixtures de comparación Python ↔ Web.

---

## Registro cronológico de hitos

### 2026-12-28 — Visión permanente, P0, P1, P2, P3 y bases de P4
- Auditoría técnica exhaustiva de `web/`, `src/earthdetail/`, `tests/`, empaquetado y CI.
- Creación y refinamiento de `docs/PRODUCT_VISION.md` y `AGENTS.md` (`e82ebc5`, `6d86f94`).
- **P0 Web (`ebda53e`):** reparación del build roto (`exportComparison`), corrección del índice espacial en objetivos anchos, soporte de puntos y líneas, validación RFC 7946 estricta, reset de reintentos en `job-model`, IndexedDB unificado, `package-lock.json` y `tsconfig` estricto.
- **P0 Python (`ceda34e`):** corrección de `\n` literales en CLI/desktop, unificación de sidecars/manifiestos y propagación de `zone_id`, defensas DTD/UTF-8 en XML, escrituras atómicas, verificación SHA-256 en `updater.py`, reproyección segura con `WarpedVRT` en `pnoa_raster.py` y `pytest.importorskip` para dependencias opcionales.
- **Conformidad Python ↔ Web (`0a9f30e`):** suite compartida `fixtures/conformance/geojson-conformance.json` ejecutada tanto en `pytest` como en `vitest`.
- **P1 Núcleo y Almacenamiento (`5b7c159`):** dominio tipado con precisión geográfica en 5 dimensiones, Web Crypto SHA-256, detección honesta de hardware, almacén OPFS inmutable + IndexedDB v3 con Web Locks, exportación/importación de proyectos y cola de revisión humana con auditoría.
- **P2 Fuentes Browser-First (`b0858d6`):** conectores PNOA WMS, OSM Overpass (+ conversor GeoJSON), Catastro INSPIRE WFS (incluyendo Canarias `EPSG:4083` y diagnóstico CORS), Overture STAC y normalizador semántico compartido.
- **P4 IA API-First y Fotogrametría etapas 1–2 (`5b1244c`):** adaptador y gobernanza de IA vía API externa (`AIGovernanceRunner`, anti-SSRF, topes de coste y consentimiento fotográfico) y parser binario JPEG/EXIF/GPS + análisis de solape y estaciones de cámara.
- **P1 Espacio de Trabajo Modular (`0f48bb8`):** interfaz web de 7 pestañas conectada de extremo a extremo, gestor multicapa Leaflet Canvas y contrato puente `1.0.0` hacia extensión.
- **P1 Motor GIS exacto (`9f98981`):** módulo `web/src/polygon-iou.ts` con triangulación por ear-clipping, recorte Sutherland-Hodgman, inclusión-exclusión de patios/huecos, proyección métrica local centrada (sin pérdida de precisión en coma flotante) y filtro semántico opcional entre fuentes.
- **P3 Extensión Manifest V3 (`71c17b2`):** extensión Chromium real bajo `extension/` (service worker, content scripts aislados con Shadow DOM y `textContent`, adaptadores de solo lectura para OSM iD y Rapid, popup, documentación y job en CI).
