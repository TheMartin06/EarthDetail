# EarthDetail — Visión del Producto y Principios Arquitectónicos

**Estado:** Referencia estratégica permanente del proyecto  
**Rama de evolución principal:** `architecture/browser-first`  
**Documentos relacionados:** [AGENTS.md](../AGENTS.md) · [BROWSER_FIRST_MIGRATION.md](BROWSER_FIRST_MIGRATION.md) · [DATA_POLICY.md](DATA_POLICY.md) · [ARCHITECTURE.md](ARCHITECTURE.md)

> **Nota importante sobre estado actual vs. visión:** Este documento define el **producto objetivo** y los principios permanentes que guían todas las decisiones técnicas de EarthDetail. Que una capacidad figure aquí **no significa que esté ya implementada**. Antes de asumir disponibilidad en código, verifica siempre la implementación real y sus pruebas automatizadas.

---

## 1. Visión general de EarthDetail

EarthDetail es una **plataforma profesional de inteligencia geográfica** diseñada para analizar territorios, detectar elementos ausentes o mal representados, cruzar múltiples fuentes cartográficas, incorporar detalle adicional mediante inteligencia artificial y fotogrametría, y generar propuestas verificables de mejora que puedan terminar integrándose en OpenStreetMap y otros flujos geoespaciales.

El propósito central es transformar un proceso hoy manual, lento y fragmentado en un **flujo de trabajo automatizado, inteligente, trazable y auditable por humanos**:

```text
Analizar zona → Descubrir y adquirir fuentes → Cruzar y comparar datos →
Detectar ausencias/errores (GIS + IA) → Procesar imágenes y fotogrametría 3D →
Generar propuestas trazables → Revisar y validar → Exportar / integrar con OSM vía extensión
```

La zona piloto inicial es **Azabal** (Extremadura, España), utilizada como banco de pruebas real, pero la arquitectura debe permanecer reutilizable a escala global, evaluando cobertura y licencias por región y por producto.

---

## 2. Principio fundamental: Browser-First y Local-First

Esta es la decisión arquitectónica rectora del proyecto:

- **La aplicación web (`web/`) es el producto principal** y debe ofrecer el máximo número posible de funcionalidades directamente desde un navegador moderno (con prioridad inicial en Chromium/Chrome).
- El usuario final debe poder abrir EarthDetail en el navegador y trabajar **sin instalar programas adicionales**, sin configurar entornos de desarrollo (Python, QGIS, Docker, CUDA, dependencias nativas) y sin servicios de procesamiento externos obligatorios.
- Siempre que sea técnicamente viable:
  - El procesamiento se ejecuta **en el equipo del usuario**, aprovechando CPU, GPU, RAM y almacenamiento local.
  - Los trabajos pesados se ejecutan en **segundo plano** sin bloquear la interfaz, con **gestión adaptativa de recursos**, **cancelación**, **checkpoints**, **recuperación ante cierre de pestaña** y **reanudación real**.
  - Las funciones esenciales funcionan **sin depender permanentemente de servidores propios ni de infraestructura de pago**.
- No se prohíbe el uso interno de Python u otras herramientas durante desarrollo, validación o utilidades auxiliares, pero **nunca deben convertirse en requisito para el usuario final**.

---

## 3. Aprovechamiento del hardware en el navegador

Las capacidades de hardware se incorporan de forma progresiva, pragmática y basada en evidencia (nunca por moda):

| Tecnología | Rol objetivo | Condición de adopción |
|---|---|---|
| **Web Workers / Shared Workers** | Procesamiento CPU en segundo plano, pools con concurrencia acotada y comunicación con `Transferable` cuando convenga. | Obligatorio para todo parseo, cálculo GIS, comparación e inferencia. |
| **WebAssembly (WASM)** | Kernels computacionales portables y de alta precisión (geometría topológica, índices espaciales, decodificación, etapas fotogramétricas). | Adoptar cuando supere claramente a JS en rendimiento o precisión y sea mantenible. |
| **WebGPU** | Inferencia IA local acelerada y cargas paralelas de visión/reconstrucción. | Siempre con detección real de adaptador (`requestAdapter()`) y **fallback automático a CPU/WASM**. |
| **WebGL** | Renderizado cartográfico denso 2D/3D (MapLibre GL JS / Three.js) y visualización de mallas/nubes de puntos. | Prioritario frente a SVG DOM cuando el volumen de entidades comprometa la fluidez. |
| **IndexedDB + OPFS** | IndexedDB para metadatos estructurados, proyectos, colas de trabajos y revisión; OPFS para activos binarios grandes (GeoParquet, COG, imágenes, nubes/mallas). | Con migraciones versionadas, control de cuotas y bloqueo multi-pestaña (`Web Locks API`). |
| **Service Workers** | Capacidades offline/PWA y caché controlada compatibles con el ciclo de vida del navegador. | Sin prometer ejecución en segundo plano tras cerrar el navegador. |

**Reglas obligatorias de hardware:**
- Detectar capacidades reales del dispositivo (núcleos lógicos, memoria aproximada, soporte WASM, adaptador y límites WebGPU, cuota de almacenamiento).
- Nunca asumir GPU compatible, RAM ilimitada ni capacidades uniformes en todos los equipos.
- Procesar por lotes/chunks con presupuestos explícitos de memoria y degradación controlada ante límites del navegador.

---

## 4. Motor GIS y fuentes de información

EarthDetail debe ofrecer **procesamiento geoespacial real**, no simples visualizaciones sobre un mapa:

- **Fuentes objetivo (progresivas):** OpenStreetMap, Overture Maps, Catastro INSPIRE, PNOA (WMS/WMTS, ortofotos COG, fichas CNIG, cuadrícula MTN25), datos LiDAR, ortofotos, modelos digitales del terreno (MDT/MDS) y otras fuentes oficiales o abiertas compatibles.
- **Capacidades GIS exigidas:** descarga/importación acotada, validación estructural y topológica, reproyección explícita y auditable de CRS, limpieza y normalización de atributos, comparación espacial precisa (geometría real, IoU poligonal, distancias a líneas/puntos, relaciones 1-a-N), reconciliación por identificadores y análisis territorial.
- **Invariantes de integridad y procedencia:**
  - Los datos originales nunca se sobrescriben ni modifican; los derivados se almacenan por separado.
  - Todo dato conserva proveedor, producto, URL, fecha de captura/adquisición, CRS explícito, licencia, atribución, huella SHA-256, historial de transformaciones y discrepancias detectadas.
  - Nunca adivinar ni reetiquetar silenciosamente un CRS.
  - Distinguir siempre entre datos **observados**, **detectados** e **inferidos** (véase [DATA_POLICY.md](DATA_POLICY.md)).

---

## 5. Inteligencia artificial y detección automática

La IA es una capacidad de apoyo para detectar elementos geográficos ausentes o mal representados, clasificarlos, contrastarlos con cartografía existente y proponer mejoras revisables.

- **Elementos objetivo (progresivos):** edificios, carreteras y caminos, aceras, muros y vallas, farolas, señalización, mobiliario/elementos urbanos y elementos del terreno.
- **Ejecución local prioritaria:** priorizar modelos ejecutables en el navegador (por ejemplo mediante ONNX Runtime Web con backend WebGPU y fallback WASM/CPU) validados con benchmarks en hardware real.
- **Alternativa externa opcional:** los servicios externos de inferencia podrán añadirse como opción explícita (*opt-in*) para cargas que excedan el dispositivo, nunca como dependencia obligatoria de las funciones esenciales.
- **Trazabilidad obligatoria:** toda detección automática debe registrar modelo/versión, fuente de entrada (p. ej. ortofoto y fecha), nivel de confianza y estado de revisión. Ninguna detección se presenta como verdad verificada ni se publica sin revisión humana.

---

## 6. Fotogrametría y reconstrucción 3D

Línea estratégica dedicada a extraer geometría tridimensional y detalle fino a partir de fotografías que no es visible en imágenes satelitales u ortofotos convencionales.

- **Pipeline por etapas independientes y verificables:**
  1. Importación, validación EXIF y organización de fotografías.
  2. Miniaturas, diagnóstico de calidad y estimación de solape.
  3. Extracción de rasgos locales (*feature extraction*).
  4. Emparejamiento de pares (*feature matching*).
  5. *Structure from Motion* (estimación de poses de cámara y nube dispersa).
  6. *Multi-View Stereo* (mapas de profundidad y reconstrucción densa).
  7. Generación de nubes de puntos, mallas 3D y texturizado.
  8. Georreferenciación (GNSS / puntos de control) e integración con capas GIS existentes.
  9. Visualización, medición tridimensional y exportación controlada.
- **Realismo de hardware:** las etapas 1–5 son el primer objetivo de prototipado local en navegador; la reconstrucción densa y mallas grandes estarán condicionadas a detección de capacidades (*capability-gated*), checkpoints persistentes y benchmarks reproducibles. No se prometerá procesamiento local universal donde el hardware no alcance; podrá ofrecerse procesamiento externo opcional solo como acelerador explícito.
- **Separación de salidas:** una reconstrucción 3D no es automáticamente apta para importación directa a OSM; las salidas 3D y los derivados cartográficos compatibles con OSM se mantienen separados.

---

## 7. OpenStreetMap y extensión de navegador

Se desarrollará una extensión dedicada (`extension/`, inicialmente Chromium Manifest V3) para conectar EarthDetail con **OpenStreetMap (iD)** y **Rapid**:

- **Función:** transferir de forma controlada propuestas revisadas desde EarthDetail, visualizarlas como superposición en el editor, inspeccionar su procedencia/licencia/confianza/geometría y facilitar la preparación de ediciones compatibles.
- **Aislamiento y seguridad:** permisos mínimos de host, adaptadores separados y testeados para OSM y Rapid, puente de mensajería versionado con lista blanca de orígenes (la extensión y la app web no comparten almacenamiento directamente), sin almacenar credenciales OSM ni inyectar HTML/scripts arbitrarios.
- **Cumplimiento estricto:** respetar las API, límites de uso y directrices comunitarias de OSM y Rapid. **Nunca** realizar ediciones o envíos de *changesets* automáticos sin acción explícita y revisión final humana.

---

## 8. Experiencia de usuario

EarthDetail debe sentirse como una herramienta cartográfica profesional, clara y mantenible:

- Espacio de trabajo centrado en el mapa (2D y 3D) con módulos organizados para proyectos, capas, fuentes, comparaciones, detecciones IA, fotogrametría/3D, cola de revisión y trabajos en segundo plano.
- Crecimiento modular de la interfaz sin caer en pantallas caóticas **ni recortar capacidades reales** por simplificar visualmente.
- Gestión real de proyectos locales, seguimiento de tareas con progreso fiable, notificaciones claras, inspección de resultados y recuperación/reanudación de trabajos.
- Transparencia total: la interfaz jamás mostrará como «disponible» o «completada» una capacidad que no esté realmente implementada y verificada.

---

## 9. Costes, independencia y dependencias

- **Prioridad estratégica:** mantener EarthDetail gratuito, abierto e independiente.
- **Evitar:** servicios de pago obligatorios, servidores propios de procesamiento como requisito, dependencias comerciales innecesarias, arquitecturas con costes recurrentes por usuario e instalaciones complejas para el usuario final.
- **Priorizar:** software libre, estándares abiertos (GeoJSON RFC 7946, GeoParquet, COG, WMS/WMTS/WFS/STAC, glTF/LAZ), bibliotecas bien mantenidas y datos abiertos con licencias documentadas.

---

## 10. Arquitectura híbrida y transición desde Python

La aplicación Python existente (`src/earthdetail/`) **no se elimina de forma automática**:

- Se conserva como **referencia de dominio probada** (especialmente en procedencia, validación RFC 7946, manifiestos, revisión humana y conectores oficiales españoles) y como **utilidad interna/CLI auxiliar** durante la migración.
- Regla de evolución:
  - El desarrollo de nuevas capacidades de producto se concentra en `web/` (y posteriormente `extension/`).
  - En `src/earthdetail/` se priorizan correcciones críticas de seguridad, exactitud GIS y pruebas, evitando duplicar indefinidamente motores distintos.
  - Las reglas compartidas (validación GeoJSON, CRS, multiparte, manifiestos, métricas y comparación) se unifican mediante **especificaciones y fixtures de conformidad compartidos** entre Python y TypeScript/WASM.

---

## 11. Principios obligatorios de desarrollo

1. **Funcionalidad real sobre apariencia:** nunca declarar terminada una función porque exista su botón o código parcial; verificar ejecución real, casos límite y pruebas.
2. **Pruebas automatizadas obligatorias:** toda corrección o funcionalidad nueva incorpora pruebas reproducibles y debe mantener CI en verde.
3. **Inmutabilidad de datos originales:** nunca modificar ni sobrescribir silenciosamente fuentes originales.
4. **Trazabilidad y seguridad desde el diseño:** validar entradas no confiables (GeoJSON, XML/GML, respuestas de red, mensajes de extensión), preservar SHA-256, CRS y licencias.
5. **Modularidad sin duplicidades:** evitar lógica duplicada entre motores, workers y capas de persistencia; documentar decisiones arquitectónicas relevantes.
6. **Sin regresiones silenciosas:** no sacrificar funcionalidades existentes ni compatibilidad sin justificación explícita.

---

## 12. Contradicciones detectadas con la arquitectura actual y soluciones propuestas

Durante la auditoría técnica inicial se identificaron tres tensiones relevantes entre el estado actual del repositorio y esta visión. Quedan registradas aquí antes de acometer cambios irreversibles:

1. **Encuadre Desktop Windows vs. Browser-First en documentación raíz:**
   - *Tensión:* `README.md`, `docs/ARCHITECTURE.md` y `docs/USER_GUIDE.md` describen la app de escritorio PySide6 (`0.3.0`/`0.4.0`) como producto principal, mientras esta visión y `docs/BROWSER_FIRST_MIGRATION.md` establecen `web/` como producto principal.
   - *Solución:* mantener los documentos históricos de 0.3/0.4 intactos como referencia de la rama desktop hasta su reemplazo, declarar `docs/PRODUCT_VISION.md` y `AGENTS.md` como referencia estratégica vigente en `architecture/browser-first`, y actualizar el `README.md` raíz solo cuando `web/` alcance una base funcional estable (fin de P1).
2. **Restricciones CORS de proveedores oficiales desde el navegador:**
   - *Tensión:* conectores como Catastro INSPIRE WFS o páginas CNIG PNOA pueden bloquear peticiones `fetch()` directas desde el navegador por cabeceras CORS o requerir flujos no directos, frente al objetivo de operar sin servidor propio obligatorio.
   - *Solución:* implementar adaptadores browser-first con detección explícita de CORS: acceso directo siempre que el servicio lo permita (Overpass, PNOA WMS/WMTS, Overture STAC/HTTP range), y flujo local asistido de descarga/importación o herramienta auxiliar opcional cuando CORS lo impida, documentando con claridad el límite sin introducir servidores de pago obligatorios.
3. **Divergencia entre los motores GIS de Python y TypeScript:**
   - *Tensión:* `src/earthdetail/` y `web/src/` actualmente implementan validadores GeoJSON y algoritmos de comparación distintos e incompatibles (y en `web/` el build está roto en `HEAD`).
   - *Solución:* cerrar primero los fallos críticos en P0, alinear ambos entornos mediante fixtures JSON de conformidad compartidos, y consolidar el motor GIS principal en `web/` (TypeScript + WASM cuando aporte precisión/velocidad).

---

## 13. Plan de desarrollo priorizado (P0–P4)

### P0 — Estabilización inmediata y corrección de fallos críticos
- **Web (`web/`):** reparar el build roto (`exportComparison` en `main.ts`), corregir el índice espacial y el soporte de puntos/líneas en `feature-comparison.ts`, llevar `geojson.ts` a paridad RFC 7946 con protección ante recursión profunda, corregir el ciclo de vida/reintento de trabajos (`job-model.ts`, `job-runner.ts`, `job-store.ts`), unificar la gestión IndexedDB sin fugas ni races, detectar honestamente CPU/WASM/WebGPU/IDB, desminificar `style.css`, fijar `package-lock.json` y ampliar pruebas unitarias.
- **Python (`src/earthdetail/` — higiene crítica y seguridad):** corregir corrupción `\n` en CLI/selftest, alinear convenciones de manifiestos y propagación de `zone_id`, corregir reproyección raster en `pnoa_raster.py`, cerrar brechas XML/SSRF/escrituras atómicas/path traversal/`updater.py`, y garantizar ejecución limpia de `pytest` con o sin extras opcionales.

### P1 — Fundación sólida de EarthDetail Web (Core Browser-First)
- Refactor modular de la interfaz y migración evaluada a renderizado WebGL (MapLibre GL JS) para grandes volúmenes vectoriales y ráster.
- Gestión completa de proyectos locales, zonas acumulativas y múltiples capas independientes (IndexedDB + OPFS, SHA-256 con Web Crypto, inspector de atributos y procedencia).
- Motor GIS real en Web Workers (pool, `Transferable`, operaciones geométricas/topológicas precisas en TS/WASM, fixtures compartidos con Python).
- Cola de trabajos reanudable con checkpoints reales, bloqueo multi-pestaña (`Web Locks`) y cola de revisión humana local en navegador.

### P2 — Integración real de fuentes geográficas en navegador
- Adaptadores browser-first para **PNOA (WMS/WMTS y COG local reproyectado)**, **OpenStreetMap (Overpass con snapshots y conversión a GeoJSON)**, **Catastro INSPIRE (incluyendo Canarias y control de paginación/CORS)** y **Overture Maps (STAC + lectura acotada GeoParquet)**.
- Normalización semántica y comparación real entre fuentes distintas (OSM ↔ Catastro ↔ Overture) con umbrales configurables y métricas de incertidumbre.

### P3 — Extensión de navegador (OpenStreetMap y Rapid)
- Extensión Chromium Manifest V3 (`extension/`) con permisos mínimos, bridge seguro con la app web, adaptadores independientes para iD y Rapid, superposición de propuestas revisadas e inspector de procedencia.
- Integración asistida bajo confirmación humana explícita; prohibición absoluta de subidas automáticas a OSM.

### P4 — Inteligencia artificial local y Fotogrametría / Reconstrucción 3D
- **IA local:** detección automática de edificios, viales y mobiliario sobre ortofotos con ONNX Runtime Web (WebGPU + fallback WASM/CPU), generando candidatos con confianza y procedencia para revisión humana.
- **Fotogrametría y 3D:** visor 3D (mallas y nubes de puntos/LiDAR con LOD) y pipeline fotogramétrico por etapas (ingesta → EXIF/solape → extracción y matching → SfM → MVS/malla/georreferenciación) con benchmarks reproducibles y puertas de capacidad hardware.
