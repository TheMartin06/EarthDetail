# AGENTS.md — Instrucciones para agentes de desarrollo en EarthDetail

Este archivo define las reglas operativas obligatorias para cualquier agente o subagente que trabaje en este repositorio.

## 1. Lectura obligatoria antes de diseñar o programar

Antes de tomar cualquier decisión arquitectónica, tecnológica o de alcance, **consulta siempre**:

1. [docs/PRODUCT_VISION.md](docs/PRODUCT_VISION.md) — Visión estratégica permanente, principios arquitectónicos, tensiones conocidas y plan priorizado **P0–P4**.
2. [docs/BROWSER_FIRST_MIGRATION.md](docs/BROWSER_FIRST_MIGRATION.md) — Guía técnica de transición hacia la arquitectura browser-first.
3. [docs/DATA_POLICY.md](docs/DATA_POLICY.md) — Política de procedencia, licencias, inmutabilidad y límites de datos.

Si detectas una contradicción real entre el código/documentación actual y [docs/PRODUCT_VISION.md](docs/PRODUCT_VISION.md), **documéntala y propón una solución antes de tomar decisiones irreversibles**.

---

## 2. Norte del producto (resumen operativo)

- **Producto principal:** aplicación web **browser-first y local-first** (`web/`), ejecutable en Chrome/navegadores modernos aprovechando CPU (Web Workers/WASM), GPU (WebGL/WebGPU con fallback), RAM y almacenamiento local (IndexedDB/OPFS) sin requerir instalaciones externas ni servidores de pago obligatorios.
- **Líneas estratégicas:** motor GIS real con múltiples fuentes (OSM, Overture, Catastro, PNOA, LiDAR, ortofotos, MDT), detección automática con IA (priorizando ejecución local), fotogrametría y reconstrucción 3D por etapas verificables, y extensión de navegador (Manifest V3) para OSM y Rapid.
- **Arquitectura híbrida:** **no elimines** `src/earthdetail/` (Python) automáticamente. Mantén el núcleo Python como referencia de dominio probada y utilidad auxiliar/interna mientras se migran y unifican capacidades hacia `web/` mediante fixtures compartidos.
- **Costes:** prioriza software libre, estándares abiertos y fuentes abiertas. Nunca introduzcas servicios de pago obligatorios ni backends requeridos para funciones esenciales.

---

## 3. Reglas obligatorias de ingeniería

- **Hechos verificados, nunca simulaciones:** no declares terminada una funcionalidad porque exista su interfaz o un stub. Toda capacidad expuesta en la UI debe estar implementada, conectada de extremo a extremo y respaldada por pruebas.
- **Detección honesta de hardware:** nunca presupongas GPU WebGPU disponible, RAM ilimitada ni soporte universal. Detecta capacidades reales en tiempo de ejecución y ofrece alternativas/fallbacks explícitos.
- **Inmutabilidad y trazabilidad de datos:** nunca sobrescribas ni modifiques fuentes originales. Conserva siempre proveedor, producto, fecha, CRS explícito, licencia, atribución, SHA-256 e historial de procesamiento. Nunca adivines un CRS.
- **Seguridad por defecto:** trata toda entrada externa (GeoJSON, XML/GML, respuestas HTTP, mensajes de extensión) como no confiable. Protege contra XSS, SSRF, redirecciones inseguras, DTD/entidades XML, path traversal, recursión ilimitada y escrituras no atómicas.
- **Revisión humana obligatoria para OSM:** **nunca** implementes envíos ni ediciones automáticas a OpenStreetMap ni a servicios de terceros. Toda propuesta generada por comparación, IA o fotogrametría debe llevar procedencia y nivel de confianza, y pasar por revisión humana explícita.
- **Modularidad sin duplicidades:** evita duplicar lógica GIS, clientes HTTP o wrappers de almacenamiento. Mantén los archivos legibles y mantenibles (no guardes CSS/TS minificados a mano ni clases monolíticas imposibles de testear).

---

## 4. Estructura del repositorio

- `web/` — Aplicación web principal (TypeScript + Vite + Vitest). Prioridad de evolución.
- `src/earthdetail/` — Biblioteca de referencia Python, CLI (`earthdetail`), interfaz desktop PySide6 (`earthdetail-desktop`) y conectores de fuentes.
- `tests/` — Pruebas automatizadas de Python (`pytest`).
- `docs/` — Visión del producto, arquitectura, política de datos, guías y hojas de ruta.
- `extension/` — *(Planificado en P3)* Extensión de navegador Manifest V3 para OSM y Rapid.
- `data/raw/` y `data/processed/` — Datos locales ignorados por Git (nunca subir datasets reales ni credenciales).

---

## 5. Flujo Git, ramas y restricciones

- Trabaja en la rama de desarrollo activa (`architecture/browser-first` o ramas temáticas derivadas según indicación del usuario).
- **Nunca modifiques `main`**, **no fusiones PRs**, **no publiques releases/tags** y **no despliegues** sin autorización explícita del usuario.
- Haz commits pequeños, coherentes y con pruebas ejecutadas antes de cada commit.
- Nunca hagas commit de credenciales, tokens, datos privados ni secuencias de escape rotas (`\n` literales).

---

## 6. Comandos de verificación obligatorios

Ejecuta siempre las comprobaciones correspondientes a los archivos modificados antes de dar una tarea por completada:

### Web (`web/`)
```bash
cd web
npm test        # Vitest
npm run build   # tsc -b && vite build (obligatorio para detectar errores de tipos)
```

### Python (raíz del repositorio)
```bash
pytest -q
ruff check src tests
```

Si una dependencia opcional de Python no está instalada en el entorno local, las pruebas dependientes deben omitirse limpiamente (`pytest.importorskip`) y el agente debe indicar explícitamente qué pruebas se ejecutaron y cuáles no pudieron correr.
