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

- **Producto principal:** aplicación web **browser-first y local-first** (`web/`), ejecutable en Chrome/navegadores modernos aprovechando CPU (Web Workers/WASM), GPU (WebGL/WebGPU con fallback), RAM y almacenamiento local (IndexedDB/OPFS) sin requerir instalaciones externas ni servidores propios obligatorios para las funciones GIS esenciales.
- **Procesamiento local vs. inferencia IA:** no confundir procesamiento local (GIS, preparación de imágenes, geometría, filtrado, postprocesamiento y gestión de trabajos en el navegador) con inferencia local de modelos. **La IA funciona preferentemente mediante proveedores externos vía APIs detrás de adaptadores independientes**, sin exigir al usuario descargar, instalar ni mantener modelos locales. La ejecución local de modelos queda únicamente como línea experimental futura.
- **Líneas estratégicas fundamentales:** motor GIS real con múltiples fuentes (OSM, Overture, Catastro, PNOA, LiDAR, ortofotos, MDT), detección automática con IA vía adaptadores API, **fotogrametría y reconstrucción 3D como capacidad diferenciadora** (arquitectura preparada desde P1 para SfM, MVS, nubes de puntos, mallas, texturizado y georreferenciación) y extensión de navegador (Manifest V3) para OSM y Rapid.
- **Arquitectura híbrida:** **no elimines** `src/earthdetail/` (Python) automáticamente. Mantén el núcleo Python como referencia de dominio probada y utilidad auxiliar/interna mientras se migran y unifican capacidades hacia `web/` mediante fixtures compartidos.
- **Costes:** prioriza software libre, estándares abiertos, fuentes abiertas y proveedores IA gratuitos, con cuotas incluidas o de bajo coste. Ninguna suscripción de IA de pago puede ser obligatoria para las funciones GIS esenciales.

---

## 3. Reglas obligatorias de ingeniería

- **Hechos verificados, nunca simulaciones:** no declares terminada una funcionalidad porque exista su interfaz o un stub. Toda capacidad expuesta en la UI debe estar implementada, conectada de extremo a extremo y respaldada por pruebas. En P1 y fases siguientes, la interfaz evoluciona siempre al servicio de funcionalidad real y verificable.
- **Detección honesta de hardware y segundo plano:** nunca presupongas GPU WebGPU disponible, RAM ilimitada ni soporte universal. Detecta capacidades reales y ofrece fallbacks explícitos. Distingue siempre entre trabajos en segundo plano con la app abierta, persistencia/recuperación tras cierre de pestaña y continuidad permitida por el navegador (**nunca prometas ejecución permanente con el navegador cerrado**).
- **Inmutabilidad, trazabilidad y precisión geográfica honesta:** nunca sobrescribas ni modifiques fuentes originales. Conserva siempre proveedor, producto, fecha, CRS explícito, resolución, precisión estimada, limitaciones, licencia, atribución, SHA-256 e historial de procesamiento. Nunca adivines un CRS ni presentes como exacta una geometría cuya precisión real no haya sido verificada (distingue resolución espacial, precisión posicional, precisión geométrica, calidad de reconstrucción e incertidumbre).
- **Gobernanza de IA y privacidad:** desacopla cada proveedor detrás de un adaptador independiente; informa de costes estimados, límites y consumo antes de tareas con posible coste; soporta topes de gasto y parada de trabajos; **nunca envíes datos privados ni fotografías a proveedores externos sin consentimiento explícito**; registra siempre proveedor, modelo, versión, fecha y nivel de confianza.
- **Seguridad por defecto:** trata toda entrada externa (GeoJSON, XML/GML, respuestas HTTP/API, mensajes de extensión) como no confiable. Protege contra XSS, SSRF, redirecciones inseguras, DTD/entidades XML, path traversal, recursión ilimitada y escrituras no atómicas.
- **Revisión humana obligatoria para OSM:** **nunca** implementes envíos ni ediciones automáticas a OpenStreetMap ni a servicios de terceros. Toda propuesta generada por comparación, IA o fotogrametría debe llevar procedencia y nivel de confianza, y pasar por revisión humana explícita.
- **Modularidad sin duplicidades:** evita duplicar lógica GIS, clientes HTTP, adaptadores o wrappers de almacenamiento. Mantén los archivos legibles y mantenibles (no guardes CSS/TS minificados a mano ni clases monolíticas imposibles de testear).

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
