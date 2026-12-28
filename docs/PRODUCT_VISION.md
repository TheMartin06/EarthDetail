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
- El usuario final debe poder abrir EarthDetail en el navegador y trabajar **sin instalar programas adicionales**, sin configurar entornos de desarrollo (Python, QGIS, Docker, CUDA, dependencias nativas), **sin descargar ni mantener modelos o runtimes locales de IA**, y sin servidores propios obligatorios para las funciones GIS esenciales.
- **Distinción fundamental entre procesamiento local e inferencia IA:** aprovechamos al máximo el ordenador del usuario (CPU, GPU, RAM y almacenamiento local) para el procesamiento GIS, preparación de imágenes, geometría, filtrado, postprocesamiento, visualización y gestión de trabajos en el navegador, mientras delegamos preferentemente la inferencia de IA en proveedores externos vía APIs integradas de forma transparente (véase la sección 5).
- No se prohíbe el uso interno de Python u otras herramientas durante desarrollo, validación o utilidades auxiliares, pero **nunca deben convertirse en requisito para el usuario final**.

### Procesamiento en segundo plano y continuidad

EarthDetail debe ejecutar trabajos locales pesados sin bloquear la interfaz mientras el usuario utiliza otras aplicaciones, contemplando de forma explícita:

- Colas de trabajos con concurrencia controlada mediante Web Workers.
- Guardado periódico de progreso y *checkpoints* persistentes.
- Cancelación limpia en cualquier etapa.
- Recuperación tras el cierre accidental de una pestaña.
- Reanudación real de trabajos cuando sea técnicamente viable.
- Gestión adaptativa de CPU, RAM y GPU según las capacidades del dispositivo.

La arquitectura y la interfaz deben distinguir siempre con honestidad tres niveles distintos:

1. **Trabajos en segundo plano mientras la aplicación está abierta:** ejecución no bloqueante en workers aunque la pestaña pierda el foco o el usuario trabaje en otras aplicaciones.
2. **Persistencia y recuperación después de cerrar la pestaña:** estado, progreso y *checkpoints* guardados en IndexedDB/OPFS para recuperar y reanudar el trabajo al reabrir EarthDetail sin perder lo avanzado.
3. **Continuidad de ejecución cuando el navegador lo permita:** uso oportunista de capacidades compatibles del ciclo de vida del navegador, **sin prometer nunca ejecución permanente con el navegador cerrado**, ya que depende de las políticas y restricciones del sistema operativo y del navegador.

---

## 3. Aprovechamiento del hardware en el navegador

Las capacidades de hardware se incorporan de forma progresiva, pragmática y basada en evidencia (nunca por moda):

| Tecnología | Rol objetivo | Condición de adopción |
|---|---|---|
| **Web Workers / Shared Workers** | Procesamiento CPU en segundo plano, pools con concurrencia controlada y comunicación con `Transferable` cuando convenga. | Obligatorio para todo parseo, cálculo GIS, preparación de imágenes, comparación y postprocesamiento. |
| **WebAssembly (WASM)** | Kernels computacionales portables y de alta precisión (geometría topológica, índices espaciales, decodificación, etapas fotogramétricas). | Adoptar cuando supere claramente a JS en rendimiento o precisión y sea mantenible. |
| **WebGPU** | Cargas paralelas de procesamiento de imágenes, geometría y etapas de visión/reconstrucción 3D (e investigación experimental opcional). | Siempre con detección real de adaptador (`requestAdapter()`) y **fallback automático a CPU/WASM**. |
| **WebGL** | Renderizado cartográfico denso 2D/3D (MapLibre GL JS / Three.js) y visualización de mallas/nubes de puntos. | Prioritario frente a SVG DOM cuando el volumen de entidades comprometa la fluidez. |
| **IndexedDB + OPFS** | IndexedDB para metadatos estructurados, proyectos, colas de trabajos, checkpoints y revisión; OPFS para activos binarios grandes (GeoParquet, COG, fotografías, nubes/mallas). | Con migraciones versionadas, control de cuotas y bloqueo multi-pestaña (`Web Locks API`). |
| **Service Workers** | Capacidades offline/PWA y caché controlada compatibles con el ciclo de vida del navegador. | Sin prometer ejecución permanente tras cerrar el navegador. |

**Reglas obligatorias de hardware:**
- Detectar capacidades reales del dispositivo (núcleos lógicos, memoria aproximada, soporte WASM, adaptador y límites WebGPU, cuota de almacenamiento).
- Nunca asumir GPU compatible, RAM ilimitada ni capacidades uniformes en todos los equipos.
- Procesar por lotes/chunks con presupuestos explícitos de memoria y degradación controlada ante límites del navegador.

---

## 4. Motor GIS, precisión geográfica y fuentes de información

EarthDetail debe ofrecer **procesamiento geoespacial real**, no simples visualizaciones sobre un mapa:

- **Fuentes objetivo (progresivas):** OpenStreetMap, Overture Maps, Catastro INSPIRE, PNOA (WMS/WMTS, ortofotos COG, fichas CNIG, cuadrícula MTN25), datos LiDAR, ortofotos, modelos digitales del terreno (MDT/MDS) y otras fuentes oficiales o abiertas compatibles.
- **Capacidades GIS exigidas:** descarga/importación acotada, validación estructural y topológica, reproyección explícita y auditable de CRS, limpieza y normalización de atributos, comparación espacial precisa (geometría real, IoU poligonal, distancias a líneas/puntos, relaciones 1-a-N), reconciliación por identificadores y análisis territorial.
- **Precisión y calidad geográfica:** EarthDetail busca el máximo nivel de detalle geográfico posible, pero debe distinguir siempre explícitamente entre:
  - **Resolución espacial de la fuente** (p. ej., tamaño de píxel de una ortofoto).
  - **Precisión posicional** (error absoluto o relativo respecto al terreno real).
  - **Precisión geométrica** (fidelidad de formas, vértices y topología).
  - **Calidad de la reconstrucción** (densidad, solape, ruido y calibración en salidas 3D/fotogramétricas).
  - **Incertidumbre de una detección automática** (confianza y posibles falsos positivos/negativos).
  - Una ortofoto de alta resolución **no garantiza precisión milimétrica**. Cada resultado debe conservar su procedencia, resolución, precisión estimada, fecha y limitaciones; **nunca se presentará como exacta una geometría cuya precisión real no haya sido verificada**.
- **Invariantes de integridad y procedencia:**
  - Los datos originales nunca se sobrescriben ni modifican; los derivados se almacenan por separado.
  - Todo dato conserva proveedor, producto, URL, fecha de captura/adquisición, CRS explícito, resolución y precisión estimada cuando se conozcan, licencia, atribución, huella SHA-256, historial de transformaciones y discrepancias detectadas.
  - Nunca adivinar ni reetiquetar silenciosamente un CRS.
  - Distinguir siempre entre datos **observados**, **detectados** e **inferidos** (véase [DATA_POLICY.md](DATA_POLICY.md)).

---

## 5. Inteligencia artificial y detección automática

La IA es una capacidad de apoyo para detectar elementos geográficos ausentes o mal representados, clasificarlos, contrastarlos con cartografía existente y proponer mejoras revisables.

- **Elementos objetivo (progresivos):** edificios, carreteras y caminos, aceras, muros y vallas, farolas, señalización, mobiliario/elementos urbanos y elementos del terreno.
- **Arquitectura preferente mediante APIs externas y adaptadores:**
  - **Sin gestión local de modelos:** el usuario **no debe descargar, instalar, configurar ni mantener** modelos de IA, runtimes ni dependencias locales adicionales.
  - **Reparto inteligente de trabajo:** la interfaz, gestión de trabajos, procesamiento GIS, preparación de imágenes, recorte/filtrado geométrico y postprocesamiento se ejecutan en el navegador aprovechando el hardware local cuando convenga, mientras la inferencia de IA se delega en proveedores externos accesibles mediante APIs integradas de forma transparente.
  - **Adaptadores desacoplados:** cada proveedor de IA se integra detrás de una interfaz común independiente para poder añadir, sustituir o combinar proveedores sin reconstruir el sistema.
  - **Ejecución local solo como vía experimental futura:** la inferencia local de modelos en el navegador podrá investigarse más adelante como posibilidad experimental, pero **nunca será un requisito ni la opción predeterminada**.
- **Control de costes, consentimiento y no obligatoriedad:**
  - Priorizar servicios gratuitos, cuotas incluidas y alternativas de bajo coste.
  - **Ninguna suscripción de IA de pago será obligatoria** para utilizar las funcionalidades GIS esenciales de EarthDetail.
  - Antes de ejecutar trabajos de IA que puedan generar cargos, informar de costes estimados, límites y consumo, y permitir al usuario establecer **límites de gasto** y **detener trabajos** en cualquier momento.
  - **Privacidad y consentimiento explícito:** nunca enviar información privada, fotografías o datos del usuario a proveedores externos sin su consentimiento explícito y visible.
- **Trazabilidad y revisión obligatoria:** toda detección automática debe registrar proveedor, modelo, versión, fecha, fuente de entrada (p. ej. ortofoto y fecha), nivel de confianza, incertidumbre/limitaciones y estado de revisión. Ninguna detección se presenta como verdad verificada ni se publica sin revisión humana.

---

## 6. Fotogrametría y reconstrucción 3D

La fotogrametría y la reconstrucción 3D constituyen una **línea estratégica fundamental y diferenciadora** de EarthDetail (nunca una funcionalidad secundaria ni prescindible), destinada a extraer geometría tridimensional y detalle fino a partir de fotografías que no aparece en los datos satelitales ni en las ortofotos convencionales.

- **Pipeline progresivo por etapas independientes y verificables:**
  1. Importación, validación EXIF y organización de fotografías.
  2. Miniaturas, diagnóstico de calidad, estimación de solape y preparación del procesamiento.
  3. Extracción de rasgos locales (*feature extraction*).
  4. Emparejamiento de pares (*feature matching*).
  5. *Structure from Motion* (estimación de poses de cámara y nube dispersa).
  6. *Multi-View Stereo* (mapas de profundidad y reconstrucción densa).
  7. Generación de nubes de puntos, mallas 3D y texturizado.
  8. Georreferenciación (GNSS / puntos de control) e integración con capas GIS existentes.
  9. Visualización, medición tridimensional y exportación controlada.
- **Preparación arquitectónica desde P1:** aunque el pipeline fotogramétrico completo se construirá progresivamente, la arquitectura de **P1** (modelo de proyecto, OPFS/IndexedDB, sistema de trabajos en segundo plano, visor y modelo de capas/procedencia) debe diseñarse desde el inicio para facilitar la incorporación posterior de *Structure from Motion*, *Multi-View Stereo*, nubes de puntos, mallas 3D, texturizado, georreferenciación e integración con capas GIS, evitando decisiones que la bloqueen o dificulten.
- **Realismo de hardware:** las primeras etapas (importación, EXIF, calidad, solape y preparación) y las etapas locales viables se implementarán progresivamente con detección de capacidades (*capability-gated*), *checkpoints* persistentes y benchmarks reproducibles. No se prometerá procesamiento local universal donde el hardware del usuario no alcance; para cargas pesadas podrá ofrecerse procesamiento externo opcional con consentimiento y control de costes, manteniendo alternativas locales cuando sea razonable.
- **Separación de salidas:** una reconstrucción 3D no es automáticamente apta para importación directa a OSM; las salidas 3D y los derivados cartográficos compatibles con OSM se mantienen separados y documentan su calidad de reconstrucción y precisión estimada.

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
- Crecimiento modular de la interfaz **al servicio de capacidades reales**, sin caer en pantallas caóticas ni recortar funcionalidades por simplificar visualmente.
- Gestión real de proyectos locales, seguimiento de tareas en segundo plano con progreso fiable, notificaciones claras, control de costes en servicios externos, inspección de resultados y recuperación/reanudación de trabajos.
- Transparencia total: la interfaz jamás mostrará como «disponible» o «completada» una capacidad que no esté realmente implementada y verificada.

---

## 9. Costes, independencia y dependencias

- **Prioridad estratégica:** mantener EarthDetail lo más gratuito, abierto e independiente posible.
- **Evitar:** servicios de pago obligatorios, servidores propios de procesamiento como requisito para funciones esenciales, suscripciones de IA obligatorias para trabajar con GIS, dependencias comerciales innecesarias, arquitecturas con costes recurrentes forzosos por usuario e instalaciones complejas para el usuario final.
- **Priorizar:** software libre, estándares abiertos (GeoJSON RFC 7946, GeoParquet, COG, WMS/WMTS/WFS/STAC, glTF/LAZ), bibliotecas bien mantenidas y datos abiertos con licencias documentadas.
- **Servicios externos (IA o cómputo pesado opcional):** se integran mediante adaptadores intercambiables priorizando capas gratuitas, cuotas incluidas o bajo coste, siempre con transparencia previa de costes/límites, topes de gasto configurables y consentimiento explícito.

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
4. **Trazabilidad, precisión honesta y seguridad desde el diseño:** validar entradas no confiables (GeoJSON, XML/GML, respuestas de red, APIs externas, mensajes de extensión), preservar SHA-256, CRS, resolución/precisión estimada y licencias.
5. **Modularidad sin duplicidades:** evitar lógica duplicada entre motores, adaptadores de proveedores, workers y capas de persistencia; documentar decisiones arquitectónicas relevantes.
6. **Sin regresiones silenciosas:** no sacrificar funcionalidades existentes ni compatibilidad sin justificación explícita.

---

## 12. Contradicciones detectadas con la arquitectura actual y soluciones propuestas

Durante la auditoría técnica inicial y la revisión estratégica se identificaron cuatro tensiones relevantes entre el estado actual del repositorio/documentación previa y esta visión. Quedan registradas aquí antes de acometer cambios irreversibles:

1. **Encuadre Desktop Windows vs. Browser-First en documentación raíz:**
   - *Tensión:* `README.md`, `docs/ARCHITECTURE.md` y `docs/USER_GUIDE.md` describen la app de escritorio PySide6 (`0.3.0`/`0.4.0`) como producto principal, mientras esta visión y `docs/BROWSER_FIRST_MIGRATION.md` establecen `web/` como producto principal.
   - *Solución:* mantener los documentos históricos de 0.3/0.4 intactos como referencia de la rama desktop hasta su reemplazo, declarar `docs/PRODUCT_VISION.md` y `AGENTS.md` como referencia estratégica vigente en `architecture/browser-first`, y actualizar el `README.md` raíz solo cuando `web/` alcance una base funcional estable (fin de P1).
2. **Restricciones CORS de proveedores oficiales desde el navegador:**
   - *Tensión:* conectores como Catastro INSPIRE WFS o páginas CNIG PNOA pueden bloquear peticiones `fetch()` directas desde el navegador por cabeceras CORS o requerir flujos no directos, frente al objetivo de operar sin servidor propio obligatorio.
   - *Solución:* implementar adaptadores browser-first con detección explícita de CORS: acceso directo siempre que el servicio lo permita (Overpass, PNOA WMS/WMTS, Overture STAC/HTTP range), y flujo local asistido de descarga/importación o herramienta auxiliar opcional cuando CORS lo impida, documentando con claridad el límite sin introducir servidores de pago obligatorios.
3. **Divergencia entre los motores GIS de Python y TypeScript:**
   - *Tensión:* `src/earthdetail/` y `web/src/` implementaron validadores GeoJSON y algoritmos de comparación distintos e incompatibles.
   - *Solución:* tras cerrar los fallos críticos en P0, alinear ambos entornos mediante fixtures JSON de conformidad compartidos y consolidar el motor GIS principal en `web/` (TypeScript + WASM cuando aporte precisión/velocidad).
4. **Enfoque de inferencia IA en `docs/BROWSER_FIRST_MIGRATION.md` vs. visión actualizada:**
   - *Tensión:* `docs/BROWSER_FIRST_MIGRATION.md` planteaba inicialmente evaluar ONNX Runtime Web en navegador como vía principal de IA, mientras la decisión estratégica definitiva prioriza servicios externos mediante adaptadores API para evitar que el usuario descargue o mantenga modelos locales.
   - *Solución:* `docs/PRODUCT_VISION.md` prevalece como referencia estratégica permanente; la arquitectura de IA en P4 usará adaptadores de proveedores API externos con control de costes y consentimiento, reservando la inferencia local únicamente como vía experimental opcional.

---

## 13. Plan de desarrollo priorizado (P0–P4)

### P0 — Estabilización inmediata y corrección de fallos críticos *(completado en `architecture/browser-first`)*
- **Web (`web/`):** reparar el build roto (`exportComparison` en `main.ts`), corregir el índice espacial y el soporte de puntos/líneas en `feature-comparison.ts`, llevar `geojson.ts` a paridad RFC 7946 con protección ante recursión profunda, corregir el ciclo de vida/reintento de trabajos (`job-model.ts`, `job-runner.ts`, `job-store.ts`), unificar la gestión IndexedDB sin fugas ni races, detectar honestamente CPU/WASM/WebGPU/IDB, desminificar `style.css`, fijar `package-lock.json` y ampliar pruebas unitarias.
- **Python (`src/earthdetail/` — higiene crítica y seguridad):** corregir corrupción `\n` en CLI/selftest, alinear convenciones de manifiestos y propagación de `zone_id`, corregir reproyección raster en `pnoa_raster.py`, cerrar brechas XML/escrituras atómicas/path traversal/`updater.py`, y garantizar ejecución limpia de `pytest` con o sin extras opcionales.

### P1 — Fundación funcional sólida de EarthDetail Web (Core Browser-First)
> **Regla rectora de P1:** P1 prioriza **funcionalidad real y verificable** sobre el rediseño estético; la interfaz evoluciona al servicio de estas capacidades y nunca al revés.
- **Proyectos locales y capas independientes:** gestión real de múltiples proyectos y zonas acumulativas, múltiples capas vectoriales/ráster independientes (visibilidad, opacidad, orden Z, estilo, zoom a capa, eliminación sin alterar originales), inspector de atributos, metadatos de resolución/precisión estimada y procedencia con SHA-256 (Web Crypto).
- **Persistencia local robusta:** almacenamiento estructurado en IndexedDB (proyectos, capas, trabajos, checkpoints, cola de revisión) combinado con OPFS para activos binarios grandes, migraciones versionadas y bloqueo multi-pestaña (`Web Locks API`).
- **Motor GIS y procesamiento en segundo plano:** operaciones geométricas/topológicas precisas en Web Workers (pool con concurrencia adaptativa y `Transferable`), fixtures de conformidad compartidos con Python, cola de trabajos en segundo plano con progreso periódico, *checkpoints*, cancelación, recuperación tras cierre de pestaña y reanudación real.
- **Revisión y validación humana:** cola local de revisión de candidatos (`proposed`/`accepted`/`rejected`, historial, notas, incertidumbre y exportación exclusiva de aceptados).
- **Arquitectura extensible desde el diseño:** contratos de módulos y almacenamiento preparados desde el inicio para enchufar posteriormente conectores de fuentes (P2), adaptadores de IA vía API externa (P4) y el módulo de fotogrametría/3D (ingesta de fotos, EXIF, SfM, MVS, nubes de puntos, mallas, texturizado y georreferenciación), junto con evaluación fundamentada del motor de mapa WebGL (p. ej. MapLibre GL JS).

### P2 — Integración real de fuentes geográficas en navegador
- Adaptadores browser-first para **PNOA (WMS/WMTS y COG local reproyectado)**, **OpenStreetMap (Overpass con snapshots y conversión a GeoJSON)**, **Catastro INSPIRE (incluyendo Canarias y control de paginación/CORS)** y **Overture Maps (STAC + lectura acotada GeoParquet)**.
- Normalización semántica, registro explícito de resolución/precisión estimada por fuente y comparación real entre fuentes distintas (OSM ↔ Catastro ↔ Overture) con umbrales configurables y métricas de incertidumbre.

### P3 — Extensión de navegador (OpenStreetMap y Rapid)
- Extensión Chromium Manifest V3 (`extension/`) con permisos mínimos, bridge seguro con la app web, adaptadores independientes para iD y Rapid, superposición de propuestas revisadas e inspector de procedencia y precisión.
- Integración asistida bajo confirmación humana explícita; prohibición absoluta de subidas automáticas a OSM.

### P4 — Inteligencia artificial vía APIs y Fotogrametría / Reconstrucción 3D
- **IA mediante adaptadores de proveedores externos:** integración transparente vía APIs desacopladas (priorizando capas gratuitas, cuotas incluidas y bajo coste), preprocesamiento/recorte/postprocesamiento local en navegador, consentimiento explícito antes de enviar datos/fotos, aviso de costes con límites de gasto y parada de trabajos, trazabilidad de proveedor/modelo/versión/fecha/incertidumbre y paso obligatorio por revisión humana. *(La inferencia local de modelos queda únicamente como línea experimental opcional futura).*
- **Fotogrametría y 3D (línea estratégica fundamental):** implementación progresiva comenzando por importación/organización de fotografías, validación EXIF, calidad, estimación de solape y preparación del procesamiento, avanzando hacia extracción/matching de rasgos, *Structure from Motion*, *Multi-View Stereo*, nubes de puntos (incluido LiDAR), mallas 3D, texturizado, georreferenciación, visualización/medición 3D e integración con capas GIS, con *checkpoints*, puertas de capacidad hardware y opción externa controlada para cargas pesadas.
