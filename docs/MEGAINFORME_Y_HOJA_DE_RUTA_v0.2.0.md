# EarthDetail — Megainforme y hoja de ruta

**Estado del informe:** 24 de diciembre de 2026  
**Versión evaluada:** 0.2.0 (build de preview; todavía no es una release estable publicada)  
**Repositorio:** https://github.com/TheMartin06/EarthDetail  
**Ámbito:** aplicación independiente para investigar, validar y preparar enriquecimiento geográfico compatible con BeamNG.Earth.

---

## 1. Resumen ejecutivo

EarthDetail es una aplicación de escritorio para Windows, independiente de BeamNG.Earth, destinada a reunir fuentes geográficas, inspeccionar sus datos, comparar representaciones y preparar propuestas que puedan ser revisadas por una persona antes de cualquier exportación.

La versión 0.1.0 estableció la base: aplicación de escritorio, zonas de trabajo, consulta de datos OSM en modo lectura, snapshots locales, inspección de servicios WMS PNOA, visor vectorial, validación GeoJSON y actualizaciones desde GitHub Releases.

La línea 0.2.0 amplía esa base con una cola de revisión de candidatos y comparación entre fuentes. La compilación Windows más reciente y los tests de CI finalizaron correctamente. El ejecutable de preview se ha generado desde GitHub Actions, pero no debe confundirse con una release publicada: aún no se ha creado la release/tag v0.2.0.

La prioridad del proyecto no es acumular funciones sin control, sino crear un flujo de datos trazable y conservador: descubrir → adquirir → conservar original → validar → comparar → revisar → exportar. Ninguna inferencia automática debe convertirse directamente en una modificación de OpenStreetMap o de BeamNG.Earth.

## 2. Objetivo y límites del producto

### Objetivo principal

Ayudar a detectar carencias, diferencias y oportunidades de mejora en datos geográficos mediante fuentes contrastables, manteniendo procedencia, licencia, fecha, cobertura y huellas SHA-256.

### Qué es EarthDetail

- Una herramienta independiente de escritorio.
- Un entorno de trabajo por zonas geográficas acumulativas.
- Un sistema de inspección y validación de datos geoespaciales.
- Una base para comparar fuentes y registrar decisiones humanas.
- Un futuro puente de exportación hacia formatos o integraciones compatibles, sujeto a revisión.

### Qué no es todavía

- No es un editor completo de mapas.
- No descarga automáticamente todos los productos PNOA, Catastro, BTN o SIGPAC.
- La inspección WMS actual consulta capacidades del servicio; no equivale a descargar ortofotos o LiDAR.
- La comparación espacial es aproximada y no certifica que dos objetos sean el mismo elemento real.
- No escribe cambios en OSM.
- No modifica el repositorio ni el despliegue de BeamNG.Earth.
- No inyecta por sí sola edificios, carreteras, vegetación o terreno en el generador del juego.

## 3. Arquitectura actual

### 3.1 Aplicación de escritorio

La interfaz está construida con PySide6 y empaquetada con PyInstaller en un ejecutable Windows x64 de un solo archivo. La aplicación conserva los datos de trabajo del usuario en la carpeta local:

`%LOCALAPPDATA%\\EarthDetail\\project\\`

El ejecutable y los datos de trabajo son conceptos separados: actualizar la aplicación no debe borrar las zonas, snapshots ni la cola de revisión.

### 3.2 Núcleo y módulos

| Módulo | Responsabilidad actual |
|---|---|
| `models.py` | Modelos de procedencia y hallazgos |
| `geojson.py` | Lectura y validación GeoJSON |
| `manifest.py` | Manifiestos, hashes y verificación de fuentes |
| `sources.py` | Catálogo descriptivo de fuentes |
| `zones.py` | Registro persistente de zonas |
| `area.py` | Bounding boxes y áreas de interés EPSG:4326 |
| `osm.py` | Construcción/consulta de descubrimiento OSM |
| `snapshot.py` | Conservación de respuestas OSM originales y manifiestos |
| `wms.py` | Inspección de capacidades WMS PNOA |
| `mapview.py` | Visor vectorial local de GeoJSON y snapshots |
| `review.py` | Cola local de candidatos y decisiones auditables |
| `compare.py` | Comparación espacial conservadora entre dos GeoJSON |
| `updater.py` | Comprobación, descarga y verificación de actualizaciones |
| `desktop.py` | Interfaz de escritorio y coordinación de tareas |

## 4. Secciones de la aplicación: qué hace cada una

### 4.1 GeoJSON validation

Permite seleccionar un archivo GeoJSON y ejecutar controles estructurales. Informa de errores y advertencias, y puede generar un informe. La validación no demuestra que la geometría represente correctamente el mundo real; comprueba que el contenido cumple las condiciones estructurales que EarthDetail aplica.

### 4.2 Zones

Mantiene un registro local de zonas de trabajo. Cada zona tiene identificador, nombre, límites geográficos y estado de progreso. El registro es acumulativo: añadir o actualizar una zona no debe eliminar las demás.

La zona piloto inicial es Azabal, en el municipio de Casar de Palomero (Cáceres, Extremadura). El diseño debe seguir siendo reutilizable para otras zonas y países.

### 4.3 OSM discovery

Consulta OpenStreetMap para descubrir elementos dentro de la zona seleccionada. La interfaz presenta recuentos generales, por ejemplo edificios, carreteras, caminos y agua.

Es una consulta de lectura. El resultado no se sube a OSM ni modifica sus datos. La respuesta puede guardarse como snapshot local para conservar una referencia reproducible.

### 4.4 OSM snapshots

Guarda la respuesta original de descubrimiento junto con un manifiesto de procedencia. El manifiesto registra la fuente, fecha de adquisición, cobertura, licencia/atribución disponible y hash SHA-256 del archivo.

Esto permite distinguir el dato original de los productos procesados posteriormente y comprobar si un archivo ha cambiado.

### 4.5 PNOA WMS inspection

Inspecciona los documentos GetCapabilities de los servicios WMS configurados para PNOA, incluyendo el servicio actual y el histórico. Permite conocer capas anunciadas y metadatos publicados por el servicio.

Importante: esta sección es una inspección de capacidades. No debe describirse como descarga de ortofotos, nubes de puntos LiDAR o modelos digitales.

### 4.6 Map viewer

Visor vectorial local para GeoJSON y snapshots OSM. Permite visualizar geometrías, acercar/alejar, desplazarse y activar/desactivar grupos de capas como edificios, carreteras, agua y otros elementos.

Limitaciones actuales: no es un editor, no incorpora todavía un mapa base online, no transforma CRS automáticamente y espera coordenadas WGS84/EPSG:4326.

### 4.7 Candidate review

Importa una FeatureCollection GeoJSON validada a una cola local de candidatos, asociada a una zona y a una etiqueta de fuente. Evita duplicados por identificador estable y conserva el historial de decisiones.

Cada candidato comienza como propuesto. Una persona puede aceptarlo o rechazarlo y añadir una nota. La exportación solo incluye candidatos aceptados y conserva metadatos e historial de revisión.

Aceptar un candidato significa que ha superado el proceso de revisión interno de EarthDetail; no implica que deba publicarse automáticamente en OSM ni que BeamNG.Earth lo vaya a consumir directamente.

### 4.8 Source comparison

Compara dos GeoJSON válidos. Busca coincidencias exactas de geometría y categoría, posibles candidatos espaciales y elementos presentes solo en una de las fuentes.

Las coincidencias aproximadas se basan en envolventes/bounding boxes y, para geometrías de área nula como líneas y puntos, en una distancia aproximada de envolventes. No es una comparación topológica exacta. Puede producir falsos positivos o dejar sin emparejar elementos equivalentes representados de forma distinta.

Por ello, los resultados son candidatos para revisión humana, no decisiones automáticas.

### 4.9 Actualizaciones

La aplicación consulta la última GitHub Release estable del repositorio. Antes de instalar, comprueba el tamaño descargado, el SHA-256 publicado por GitHub y la cabecera de ejecutable Windows. La actualización se prepara como un nuevo ejecutable y se transfiere el control al reiniciar, evitando sobrescribir el EXE que está en uso.

Una pre-release no se considera la última release estable por este mecanismo. Las releases de prueba deben identificarse claramente para evitar expectativas equivocadas.

## 5. Flujo de trabajo recomendado

1. Crear o seleccionar una zona.
2. Consultar el catálogo y confirmar qué fuentes son realmente accesibles para esa zona.
3. Registrar fecha, cobertura, resolución, licencia y atribución antes de adquirir datos.
4. Guardar originales sin modificarlos y crear manifiestos/hash.
5. Validar estructura y CRS.
6. Visualizar los datos en el mapa.
7. Comparar fuentes y clasificar diferencias.
8. Importar únicamente propuestas suficientemente fundamentadas a Candidate review.
9. Revisar cada propuesta, dejando una nota cuando sea necesario.
10. Exportar solo elementos aceptados.
11. Preparar una integración específica para el destino, sin mezclar datos exclusivos del simulador con datos cartográficos generales.

## 6. Fuentes geográficas previstas

El catálogo actual es descriptivo y no significa que exista ya un descargador funcional para cada fuente.

| Fuente | Uso previsto | Estado dentro de EarthDetail |
|---|---|---|
| OpenStreetMap | Referencia de objetos cartográficos existentes | Descubrimiento de lectura y snapshots |
| PNOA ortofoto | Contrastar huellas, trazados y cambios visibles | Inspección de capacidades WMS; adquisición pendiente |
| PNOA LiDAR | Alturas, relieve, estructuras y análisis 3D | Fuente catalogada; ingestión/procesado pendiente |
| Catastro INSPIRE | Parcelas y edificios, según producto/licencia | Catalogada; conector pendiente |
| BTN | Contexto topográfico y elementos de referencia | Catalogada; conector pendiente |
| SIGPAC | Parcelas y usos agrarios | Catalogada; conector pendiente |
| Overture | Fuente global complementaria y snapshots de datos | Investigación/ingestión pendiente |

Antes de usar cualquier fuente hay que revisar sus términos vigentes, atribución, restricciones de redistribución y compatibilidad con el destino. No se debe asumir que una licencia autoriza cualquier importación masiva.

## 7. Investigación de compatibilidad con BeamNG.Earth

La investigación previa de los repositorios públicos de BeamNG.Earth identificó un sistema de add-ons y companion, junto con una API de consulta de estado/posición y datos cargados. El companion feed local observado es de lectura.

La API consultada permite acceder a funciones como pose, conversión geo/juego, edificios cargados, altura de terreno y estado de colisión. No se encontró un método público genérico que permita insertar desde un add-on arbitrario capas cartográficas completas en el generador.

Por tanto, se deben separar dos líneas:

**Integración superficial (add-on/companion):** paneles, marcadores, herramientas auxiliares y comunicación con el juego dentro de los puntos de extensión que el proyecto soporte.

**Integración profunda:** cambios o extensiones del pipeline que genera teselas, terreno, carreteras, edificios, vegetación y colisiones. Esto requeriría cooperación/soporte del núcleo de BeamNG.Earth o una interfaz formal mantenida por el proyecto.

En BeamNG, las mallas procedurales y las colisiones tienen costes importantes. La investigación previa observó recomendaciones de mantener mallas pequeñas y gestionar LOD/streaming; reconstruir colisiones puede causar pausas. No se debe diseñar una importación masiva sin presupuestos de geometría, memoria y colisión.

No se deben modificar repositorios originales ni producción. Cualquier prototipo debe permanecer en EarthDetail o en un fork/entorno aislado expresamente autorizado.

## 8. Política de datos y seguridad

- Mantener originales inmutables y productos procesados separados.
- Registrar proveedor, URL, fecha, licencia, atribución, CRS, cobertura y hash.
- No eliminar silenciosamente datos de zonas anteriores.
- No mezclar fuentes con licencias incompatibles.
- No inferir alturas, edificios o carreteras como hechos sin validación.
- No subir cambios a OSM automáticamente.
- No exportar datos exclusivos de BeamNG como si fueran cartografía OSM.
- Mantener los tokens/credenciales fuera del repositorio y de los logs.
- Evitar servicios de pago y cuotas de terceros siempre que sea posible.
- Mantener los procesos de red con timeout y límites de tamaño.
- Toda exportación externa debe ser revisada por una persona.

## 9. Estado de la versión 0.2.0

### Implementado en el candidato

- Base de aplicación Windows y actualización desde GitHub Releases.
- Registro de zonas y áreas de interés.
- Catálogo inicial de fuentes.
- Descubrimiento OSM de solo lectura y snapshots.
- Manifiestos y verificación SHA-256.
- Inspección WMS PNOA.
- Visor vectorial local.
- Validación GeoJSON.
- Cola de candidatos con aceptación/rechazo e historial.
- Comparación entre dos fuentes GeoJSON.
- CLI para validación, hash, manifiestos, revisión y comparación.
- Documentación de arquitectura, usuario, política de datos y flujos.

### Verificación

La última ejecución de GitHub Actions conocida para el commit de documentación de la comparación terminó con éxito y generó un artefacto Windows x64. La versión descargada como preview fue comprobada por su cabecera MZ y SHA-256.

Esto acredita que el pipeline de tests/build terminó correctamente en ese commit; no sustituye pruebas manuales en diferentes equipos Windows ni valida todavía datos reales de todas las fuentes.

### Pendiente antes de declarar v0.2.0 release

- Prueba manual del EXE en Windows por el usuario.
- Revisar las pestañas principales con datos de prueba y, cuando proceda, datos reales.
- Confirmar que la carpeta de proyecto persiste entre actualizaciones.
- Revisar errores de red, archivos inválidos y mensajes de error.
- Confirmar que Candidate review no exporta rechazados ni propuestas pendientes.
- Revisar el comparador con casos reales y falsos positivos.
- Confirmar el tag y el asset de release solo después de la validación final.

## 10. Hoja de ruta propuesta

### Fase A — Cerrar 0.2.0

- Validación manual del EXE.
- Corregir fallos reproducibles de interfaz, persistencia y flujos.
- Revisar el empaquetado y el updater.
- Publicar release estable v0.2.0 cuando se haya aceptado el preview.

**Criterio de salida:** el usuario ha probado el EXE, las pruebas automáticas pasan y el asset publicado coincide con el build aprobado.

### Fase B — Comparación visual y revisión más eficiente (0.3.x)

- Mostrar resultados de comparación en tablas separadas: exactos, candidatos y exclusivos.
- Permitir seleccionar un resultado y localizar ambas geometrías en el visor.
- Añadir filtros por categoría, fuente y estado.
- Exportar informe de comparación desde la interfaz.
- Añadir un resumen de incertidumbre y razones de emparejamiento.
- Mejorar las métricas de distancia y la comparación geométrica, sin convertir candidatos en verdades automáticas.

**Criterio de salida:** una persona puede inspeccionar una diferencia desde el informe hasta las geometrías originales y documentar su decisión.

### Fase C — Adquisición controlada de datos (0.4.x)

- Descubrimiento de cobertura por fuente y AOI.
- Metadatos de fecha, resolución, tamaño, licencia y atribución.
- Descarga selectiva y reanudable cuando los servicios lo permitan.
- Almacenamiento raw, manifiestos y hashes automáticos.
- Límites de tamaño, timeout, caché y gestión de errores.
- Empezar por una fuente pública y estable para el piloto, no activar todos los conectores a la vez.

**Criterio de salida:** se puede descargar una muestra pequeña de forma reproducible y demostrar su procedencia e integridad.

### Fase D — Procesamiento geoespacial (0.5.x)

- Transformaciones CRS explícitas y auditables.
- Recorte por AOI y validación de geometrías.
- Normalización de atributos y categorías.
- Herramientas de altura/relieve con datos LiDAR cuando la licencia y cobertura lo permitan.
- Comparación de cambios entre fechas.
- Detección asistida de posibles edificios, carreteras y elementos ausentes, siempre como propuestas.

**Criterio de salida:** cada producto procesado conserva vínculo con sus fuentes originales y sus limitaciones.

### Fase E — Integración EarthDetail ↔ BeamNG.Earth (0.6.x)

- Definir un formato de intercambio propio, versionado y documentado.
- Prototipo de add-on/companion de bajo riesgo dentro de APIs públicas.
- Comprobar qué puede mostrarse sin tocar el núcleo.
- Investigar una interfaz formal para capas adicionales.
- Si se requiere integración profunda, preparar una propuesta técnica para los mantenedores, no modificar producción.

**Criterio de salida:** demostrar una integración aislada, reversible y compatible con las interfaces documentadas.

### Fase F — Preparación para uso amplio (0.7.x–1.0)

- Perfiles regionales y fuentes por país.
- Pruebas de rendimiento con zonas grandes.
- Versionado de esquemas y migraciones de datos locales.
- Instalador/actualizador robusto y firma del ejecutable si en el futuro se dispone de un certificado sin coste prohibitivo.
- Documentación de usuario, ejemplos y datasets de demostración con licencias claras.
- Auditoría de licencias, privacidad, seguridad y reproducibilidad.

**Criterio de salida:** usuarios externos pueden instalar, entender, actualizar y reproducir un flujo de trabajo sin depender de datos privados del desarrollador.

## 11. Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| Licencias incompatibles | Revisar cada fuente y destino por separado; conservar atribución |
| Falsos positivos en comparación | Presentar candidatos, razones y geometrías; revisión humana |
| CRS incorrecto | Exigir CRS conocido y transformaciones explícitas |
| Servicios públicos inestables | Timeouts, reintentos prudentes, caché y snapshots |
| Archivos grandes | Descarga por AOI/teselas, límites y procesamiento incremental |
| Actualización defectuosa | SHA-256, tamaño, validación de EXE y despliegue por handoff |
| Cambios incompatibles en BeamNG.Earth | Integración aislada y basada en interfaces documentadas |
| Cuotas/costes | Priorizar software libre, fuentes abiertas y operaciones locales |

## 12. Definición de éxito del proyecto

EarthDetail habrá alcanzado su objetivo cuando permita:

1. Definir una zona geográfica y conservar su historial.
2. Adquirir fuentes con licencia y procedencia claras.
3. Validar y comparar datos de distintas fuentes.
4. Identificar carencias sin inventar hechos.
5. Revisar propuestas y conservar decisiones auditables.
6. Exportar datos aceptados a formatos documentados.
7. Integrarse con BeamNG.Earth de forma segura, reversible y técnicamente soportada.
8. Repetir el proceso en otras regiones sin depender de servicios de pago.

## 13. Referencias de trabajo

- Repositorio EarthDetail: https://github.com/TheMartin06/EarthDetail
- BeamNG.Earth: https://github.com/TecnaGamer/BeamNG.Earth
- BeamNG.Earth-data: https://github.com/TecnaGamer/BeamNG.Earth-data
- Informe de investigación sobre fuentes y flujo OSM: https://agent.tinyfish.ai/research/01a2a23b-c32e-7cf3-8b1a-34e91d8d7c92

---

**Nota de estado:** este documento describe la implementación y la investigación conocidas a fecha indicada. Las fases futuras son una propuesta de planificación, no funcionalidades ya implementadas ni compromisos de fecha.
