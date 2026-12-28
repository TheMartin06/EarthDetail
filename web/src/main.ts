import "leaflet/dist/leaflet.css";
import "./style.css";
import { createJob, type ProcessingJob } from "./job-model";
import { LocalJobRunner } from "./job-runner";
import { listJobs, recoverInterruptedJobs, saveJob } from "./job-store";
import type { FeatureComparison } from "./feature-comparison";
import { buildDiscrepancyCollection } from "./comparison-export";
import { sha256Hex } from "./core/hash";
import { detectHardwareProfile } from "./core/hardware";
import {
  buildAcceptedCandidatesExport,
  createReviewCandidate,
  decideReviewCandidate,
  reopenReviewCandidate
} from "./core/review-queue";
import {
  createDefaultAzabalProject,
  validateSafeIdentifier,
  validateWgs84Bounds,
  type PhotoAssetRecord,
  type ReviewCandidate,
  type Wgs84Bounds,
  type WorkspaceLayer,
  type WorkspaceProject
} from "./core/types";
import { createBinaryAssetStore } from "./storage/opfs-store";
import {
  buildPortableProjectBundle,
  deleteWorkspaceLayer,
  listProjectLayers,
  listProjectPhotos,
  listReviewCandidates,
  listWorkspaceProjects,
  savePhotoAsset,
  saveReviewCandidate,
  saveWorkspaceLayer,
  saveWorkspaceProject
} from "./storage/workspace-store";
import { PNOA_PRESETS, inspectPnoaCapabilities } from "./sources/pnoa-wms";
import { queryOverpassOsm } from "./sources/osm-overpass";
import { inspectCatastroForBounds, type CatastroTheme } from "./sources/catastro-wfs";
import { discoverOvertureForBounds } from "./sources/overture-stac";
import { parseJpegExif } from "./photogrammetry/exif-parser";
import { analyzePhotoSet, estimateGroundFootprintMeters } from "./photogrammetry/photo-analyzer";
import { AIGovernanceRunner, DEFAULT_AI_DETECTION_CLASSES } from "./ai/ai-adapter";
import { GenericVisionAPIAdapter } from "./ai/providers/http-vision-adapter";
import { dispatchApprovedProposalsToExtension } from "./bridge/extension-bridge";
import { escapeHtml, MapWorkspace } from "./map/map-workspace";

const MAX_GEOJSON_BYTES = 100 * 1024 * 1024;
const LAYER_PALETTE = ["#55d6a0", "#70a9ff", "#f08a72", "#f2c14e", "#c59bff", "#67d7e8"];

type TabId = "layers" | "sources" | "compare" | "review" | "photogrammetry" | "ai" | "jobs";

const jobRunner = new LocalJobRunner();
const assetStore = createBinaryAssetStore();
const aiRunner = new AIGovernanceRunner(0);

let activeTab: TabId = "layers";
let activeProject: WorkspaceProject = createDefaultAzabalProject();
let layers: WorkspaceLayer[] = [];
let reviewCandidates: ReviewCandidate[] = [];
let projectPhotos: PhotoAssetRecord[] = [];
let jobsCache: ProcessingJob[] = [];

let importSequence = 0;
let comparisonSequence = 0;
let jobSequence = 0;
let toastTimer: number | null = null;
let activeComparisonWorker: Worker | null = null;
let activeAiAbort: AbortController | null = null;
let geojsonWorker: Worker | null = null;

let latestComparison: {
  result: FeatureComparison;
  sourceLayer: WorkspaceLayer;
  targetLayer: WorkspaceLayer;
} | null = null;

const pendingImports = new Map<number, { resolve: (data: GeoJSON.FeatureCollection) => void; reject: (error: Error) => void }>();

function createGeoJSONWorker(): Worker {
  const worker = new Worker(new URL("./geojson.worker.ts", import.meta.url), { type: "module" });
  worker.addEventListener("message", (event: MessageEvent<{ id: number; ok: boolean; data?: GeoJSON.FeatureCollection; error?: string }>) => {
    const pending = pendingImports.get(event.data.id);
    if (!pending) return;
    pendingImports.delete(event.data.id);
    if (event.data.ok && event.data.data) pending.resolve(event.data.data);
    else pending.reject(new Error(event.data.error ?? "No se pudo importar el GeoJSON."));
  });
  const failAll = (message: string) => {
    for (const pending of pendingImports.values()) pending.reject(new Error(message));
    pendingImports.clear();
    worker.terminate();
    geojsonWorker = null;
  };
  worker.addEventListener("error", () => failAll("El trabajador de importación GeoJSON ha fallado."));
  worker.addEventListener("messageerror", () => failAll("Error al deserializar la respuesta del trabajador GeoJSON."));
  return worker;
}

function importGeoJSONInWorker(file: File): Promise<GeoJSON.FeatureCollection> {
  if (file.size > MAX_GEOJSON_BYTES) {
    return Promise.reject(new Error("El archivo supera el límite inicial de 100 MiB."));
  }
  const id = ++importSequence;
  if (!geojsonWorker) geojsonWorker = createGeoJSONWorker();
  const worker = geojsonWorker;
  return new Promise((resolve, reject) => {
    pendingImports.set(id, { resolve, reject });
    worker.postMessage({ id, file });
  });
}

function createSyntheticDemoLayer(projectId: string): WorkspaceLayer {
  const now = Date.now();
  const demo: GeoJSON.FeatureCollection = {
    type: "FeatureCollection",
    features: [{
      type: "Feature",
      id: "synthetic-1",
      properties: { class: "building", synthetic: true, label: "Edificio de ejemplo (sintético)" },
      geometry: {
        type: "Polygon",
        coordinates: [[
          [-6.3001, 40.2974], [-6.3000, 40.2974], [-6.3000, 40.2975],
          [-6.3001, 40.2975], [-6.3001, 40.2974]
        ]]
      }
    }]
  };
  return {
    id: `layer-synthetic-${projectId}`,
    projectId,
    zoneId: "azabal-core",
    name: "Ejemplo de edificios (sintético)",
    sourceType: "synthetic",
    visible: true,
    opacity: 0.9,
    order: 0,
    color: "#55d6a0",
    isSynthetic: true,
    featureCount: 1,
    provenance: {
      provider: "EarthDetail (ejemplo sintético)",
      product: "Huella de demostración",
      licence: "Dominio público / ejemplo sintético",
      attribution: "Datos sintéticos de demostración",
      acquiredAt: new Date(now).toISOString(),
      sourceCrs: "EPSG:4326",
      evidenceClass: "inferred",
      quality: {
        spatialResolution: "Sintético",
        positionalAccuracy: "No representa un edificio real",
        limitations: ["Dato sintético incluido solo para demostrar el visor local."]
      },
      processing: ["Generado localmente como ejemplo inicial"]
    },
    data: demo,
    createdAt: now,
    updatedAt: now
  };
}

function downloadJsonFile(filename: string, payload: unknown, mime = "application/json;charset=utf-8"): void {
  const blob = new Blob([JSON.stringify(payload, null, 2) + "\n"], { type: mime });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function getActiveZone() {
  return activeProject.zones.find(z => z.zoneId === activeProject.activeZoneId) ?? activeProject.zones[0];
}

document.querySelector<HTMLDivElement>("#app")!.innerHTML = `
  <div class="shell">
    <header class="topbar">
      <a class="brand" href="#" aria-label="EarthDetail inicio">
        <span class="brand-mark">E</span>
        <span>EarthDetail</span>
        <small>BROWSER-FIRST · LOCAL-FIRST</small>
      </a>
      <div class="top-status">
        <span class="status-dot"></span>
        <span id="top-zone-badge">Zona: Azabal núcleo</span>
        <span class="sep">·</span>
        <span id="top-layer-badge">0 capas</span>
        <span class="sep">·</span>
        <span id="top-review-badge">0 en revisión</span>
      </div>
      <div class="top-actions">
        <button id="export-bundle-button" class="button button-secondary">Exportar proyecto</button>
        <button id="save-button" class="button button-primary">Guardar estado</button>
      </div>
    </header>
    <div class="workspace">
      <aside class="sidebar">
        <nav class="tab-bar" role="tablist" aria-label="Módulos de EarthDetail">
          <button class="tab-btn active" data-tab="layers" role="tab">Capas</button>
          <button class="tab-btn" data-tab="sources" role="tab">Fuentes</button>
          <button class="tab-btn" data-tab="compare" role="tab">Comparar</button>
          <button class="tab-btn" data-tab="review" role="tab">Revisión</button>
          <button class="tab-btn" data-tab="photogrammetry" role="tab">3D / Fotos</button>
          <button class="tab-btn" data-tab="ai" role="tab">IA (APIs)</button>
          <button class="tab-btn" data-tab="jobs" role="tab">Equipo</button>
        </nav>

        <div id="tab-layers" class="tab-panel active">
          <section class="panel-section">
            <div class="section-heading"><h2>Proyecto y Zonas</h2><span class="pill" id="zone-count">1</span></div>
            <label class="field-label" for="zone-select">Zona activa (AOI WGS84)</label>
            <div class="inline-row">
              <select id="zone-select" class="input-control"></select>
              <button id="zoom-zone-button" class="button button-secondary compact">Encuadrar</button>
            </div>
            <details class="sub-box">
              <summary>Añadir nueva zona acumulativa</summary>
              <div class="form-stack">
                <input id="new-zone-id" class="input-control" placeholder="ID seguro (ej. azabal-norte)" />
                <input id="new-zone-name" class="input-control" placeholder="Nombre visible" />
                <input id="new-zone-bounds" class="input-control" placeholder="west,south,east,north" value="-6.306,40.294,-6.294,40.301" />
                <button id="add-zone-button" class="button button-secondary full">Guardar zona</button>
              </div>
            </details>
          </section>

          <section class="panel-section">
            <div class="section-heading"><h2>Capas independientes</h2><span class="count" id="layer-count">0</span></div>
            <button id="import-geojson-button" class="button button-primary full">Importar GeoJSON local…</button>
            <input id="geojson-file-input" type="file" accept=".json,.geojson,application/geo+json,application/json" hidden />
            <p class="hint">Validación RFC 7946 en Web Worker + SHA-256 + copia inmutable en OPFS. Originales nunca modificados.</p>
            <div id="layer-list" class="stack-list"></div>
          </section>
        </div>

        <div id="tab-sources" class="tab-panel">
          <section class="panel-section">
            <div class="section-heading"><h2>PNOA (IGN España · WMS)</h2><span class="pill">Visualización</span></div>
            <div class="inline-row">
              <button id="add-pnoa-ma-button" class="button button-secondary full">PNOA Actual</button>
              <button id="add-pnoa-hist-button" class="button button-secondary full">PNOA Histórico</button>
            </div>
            <button id="inspect-pnoa-button" class="button button-secondary full">Comprobar GetCapabilities</button>
            <p class="hint">Capa de visualización WMS; una ortofoto de alta resolución no garantiza precisión milimétrica.</p>
          </section>

          <section class="panel-section">
            <div class="section-heading"><h2>OpenStreetMap (Overpass)</h2><span class="pill">Solo lectura</span></div>
            <button id="query-osm-button" class="button button-primary full">Consultar zona activa en OSM</button>
            <p class="hint">Consulta acotada (≤ 0,05 deg²), guarda snapshot raw SHA-256 y crea capa vectorial GeoJSON. Nunca sube ediciones.</p>
          </section>

          <section class="panel-section">
            <div class="section-heading"><h2>Catastro INSPIRE WFS</h2><span class="pill">4 km² máx</span></div>
            <select id="catastro-theme" class="input-control">
              <option value="buildings">Edificios (BU.BUILDING)</option>
              <option value="parcels">Parcelas (CP.CADASTRALPARCEL)</option>
              <option value="addresses">Direcciones (AD.ADDRESS)</option>
            </select>
            <button id="inspect-catastro-button" class="button button-secondary full">Inspeccionar Catastro (incl. Canarias)</button>
          </section>

          <section class="panel-section">
            <div class="section-heading"><h2>Overture Maps (STAC)</h2><span class="pill">100 km² máx</span></div>
            <button id="inspect-overture-button" class="button button-secondary full">Descubrir última release STAC</button>
          </section>

          <div id="source-output" class="info-box hint">Selecciona una fuente oficial para inspeccionar o adquirir datos de la zona activa.</div>
        </div>

        <div id="tab-compare" class="tab-panel">
          <section class="panel-section">
            <div class="section-heading"><h2>Comparación espacial (Worker)</h2></div>
            <label class="field-label" for="compare-source-select">Capa A (referencia)</label>
            <select id="compare-source-select" class="input-control"></select>
            <label class="field-label" for="compare-target-select">Capa B (objetivo)</label>
            <select id="compare-target-select" class="input-control"></select>
            <div class="inline-row">
              <div>
                <label class="field-label" for="compare-overlap">Solape mín.</label>
                <input id="compare-overlap" class="input-control" type="number" min="0" max="1" step="0.05" value="0.35" />
              </div>
              <div>
                <label class="field-label" for="compare-distance">Dist. máx. (m)</label>
                <input id="compare-distance" class="input-control" type="number" min="0" max="500" step="1" value="12" />
              </div>
            </div>
            <label class="checkbox-row"><input id="compare-exact-iou" type="checkbox" checked /> IoU exacto de polígonos 2D (cóncavos y patios)</label>
            <label class="checkbox-row"><input id="compare-semantic-match" type="checkbox" /> Exigir misma categoría semántica (OSM/Catastro/Overture)</label>
            <button id="compare-button" class="button button-primary full">Comparar capas seleccionadas</button>
            <div id="comparison-summary" class="info-box hint">Selecciona dos capas vectoriales para detectar coincidencias y discrepancias.</div>
            <button id="queue-discrepancies-button" class="button button-secondary full" disabled>Enviar discrepancias a Revisión</button>
            <button id="export-comparison-button" class="button button-secondary full" disabled>Exportar discrepancias GeoJSON</button>
            <button id="clear-comparison-button" class="button button-secondary full" disabled>Limpiar overlay</button>
          </section>
        </div>

        <div id="tab-review" class="tab-panel">
          <section class="panel-section">
            <div class="section-heading"><h2>Cola de revisión humana</h2><span class="count" id="review-count">0</span></div>
            <p class="hint">Ningún candidato se sube automáticamente a OSM. Solo los aceptados explícitamente se exportan o transfieren a la extensión.</p>
            <select id="review-filter" class="input-control">
              <option value="all">Todos los estados</option>
              <option value="proposed">Pendientes (proposed)</option>
              <option value="accepted">Aceptados (accepted)</option>
              <option value="rejected">Rechazados (rejected)</option>
            </select>
            <div class="inline-row">
              <button id="export-accepted-button" class="button button-primary full">Exportar aceptados</button>
              <button id="send-extension-button" class="button button-secondary full">Enviar a Extensión</button>
            </div>
            <div id="review-list" class="stack-list"></div>
          </section>
        </div>

        <div id="tab-photogrammetry" class="tab-panel">
          <section class="panel-section">
            <div class="section-heading"><h2>Fotogrametría y 3D</h2><span class="pill">Etapas 1–2</span></div>
            <p class="hint">Importa fotografías JPEG locales: extracción binaria EXIF/GPS en navegador, huellas estimadas, solape entre pares y diagnóstico previo a SfM/MVS.</p>
            <label class="field-label" for="photo-altitude-agl">Altura estimada sobre terreno (m AGL)</label>
            <input id="photo-altitude-agl" class="input-control" type="number" min="2" max="500" value="50" />
            <button id="import-photos-button" class="button button-primary full">Importar fotografías JPEG…</button>
            <input id="photo-file-input" type="file" accept="image/jpeg,.jpg,.jpeg" multiple hidden />
            <button id="publish-cameras-layer-button" class="button button-secondary full" disabled>Añadir estaciones de cámara al mapa</button>
            <div id="photo-diagnostics" class="info-box hint">Todavía no hay fotografías importadas en este proyecto.</div>
            <div id="photo-list" class="stack-list"></div>
          </section>
        </div>

        <div id="tab-ai" class="tab-panel">
          <section class="panel-section">
            <div class="section-heading"><h2>IA vía API externa</h2><span class="pill">Sin modelos locales</span></div>
            <p class="hint">La inferencia se delega en proveedores externos mediante adaptadores. No necesitas descargar modelos ni suscripciones para el GIS esencial.</p>
            <label class="field-label" for="ai-endpoint">Endpoint HTTPS del proveedor</label>
            <input id="ai-endpoint" class="input-control" placeholder="https://api.proveedor.org/v1/detect" />
            <div class="inline-row">
              <input id="ai-model" class="input-control" placeholder="Modelo" value="geo-detect-v1" />
              <input id="ai-cost" class="input-control" type="number" min="0" step="0.001" value="0" title="Coste estimado USD/petición" />
            </div>
            <label class="field-label" for="ai-cap">Límite máximo de gasto de sesión (USD)</label>
            <input id="ai-cap" class="input-control" type="number" min="0" step="0.01" value="0.00" />
            <label class="field-label" for="ai-key">Token API (solo en memoria de sesión, nunca guardado)</label>
            <input id="ai-key" class="input-control" type="password" autocomplete="off" placeholder="Opcional según proveedor" />
            <label class="check-row"><input id="ai-consent-send" type="checkbox" /> <span>Consiento enviar el AOI/metadatos a este proveedor externo</span></label>
            <label class="check-row"><input id="ai-consent-photos" type="checkbox" /> <span>Consiento enviar fotografías de usuario (si aplica)</span></label>
            <div class="inline-row">
              <button id="ai-run-button" class="button button-primary full">Ejecutar detección IA</button>
              <button id="ai-stop-button" class="button button-secondary compact" disabled>Detener</button>
            </div>
            <div id="ai-status" class="info-box hint">Clases objetivo: ${DEFAULT_AI_DETECTION_CLASSES.map(c => c.label).join(", ")}. Gasto sesión: $0.0000.</div>
          </section>
        </div>

        <div id="tab-jobs" class="tab-panel">
          <section class="panel-section">
            <div class="section-heading"><h2>Trabajos en segundo plano</h2><span class="count" id="job-count">0</span></div>
            <p class="hint">1) Segundo plano activo con app abierta (Web Workers). 2) Persistencia y recuperación tras cierre de pestaña (IndexedDB/OPFS). 3) Sin ejecución garantizada con navegador cerrado.</p>
            <div id="job-list" class="job-list"><p class="hint">Todavía no hay trabajos registrados.</p></div>
          </section>
          <section class="panel-section">
            <div class="section-heading"><h2>Hardware y almacenamiento</h2><span class="pill">REAL</span></div>
            <div id="hardware-panel" class="stack-list"><p class="hint">Detectando capacidades…</p></div>
          </section>
        </div>
      </aside>

      <main class="map-area">
        <div class="map-toolbar">
          <div><b>Visor geográfico multicapa</b><span> · EPSG:4326 · Canvas</span></div>
          <div class="map-actions">
            <span class="source-tag" id="storage-backend-tag">OPFS / IndexedDB</span>
          </div>
        </div>
        <div id="map" role="application" aria-label="Mapa geográfico de EarthDetail"></div>
        <div class="map-legend">
          <span class="legend-square"></span> Capas vectoriales independientes
          <span class="legend-aoi"></span> AOI zona activa
          <span class="legend-note">Originales inmutables · Revisión humana obligatoria antes de OSM</span>
        </div>
      </main>
    </div>
    <div id="toast" class="toast" role="status" aria-live="polite"></div>
  </div>
`;

const workspace = new MapWorkspace("map");
const toast = document.querySelector<HTMLDivElement>("#toast")!;

function notify(message: string): void {
  if (toastTimer !== null) window.clearTimeout(toastTimer);
  toast.textContent = message;
  toast.classList.add("visible");
  toastTimer = window.setTimeout(() => {
    toast.classList.remove("visible");
    toastTimer = null;
  }, 3600);
}

function updateTopBadges(): void {
  const zone = getActiveZone();
  document.querySelector<HTMLElement>("#top-zone-badge")!.textContent = `Zona: ${zone?.name ?? "Sin zona"}`;
  document.querySelector<HTMLElement>("#top-layer-badge")!.textContent = `${layers.length} capa(s)`;
  const proposedCount = reviewCandidates.filter(c => c.status === "proposed").length;
  document.querySelector<HTMLElement>("#top-review-badge")!.textContent = `${proposedCount} pendiente(s) revisión`;
}

function renderZones(): void {
  const select = document.querySelector<HTMLSelectElement>("#zone-select")!;
  document.querySelector<HTMLElement>("#zone-count")!.textContent = String(activeProject.zones.length);
  select.innerHTML = activeProject.zones
    .map(z => `<option value="${escapeHtml(z.zoneId)}" ${z.zoneId === activeProject.activeZoneId ? "selected" : ""}>${escapeHtml(z.name)} (${escapeHtml(z.zoneId)})</option>`)
    .join("");
  const active = getActiveZone();
  workspace.setActiveZoneBounds(active ? active.bounds : null, active?.name ?? "Zona activa");
  updateTopBadges();
}

function renderCompareSelectors(): void {
  const vectorLayers = layers.filter(l => Boolean(l.data));
  const optionsHtml = vectorLayers.length
    ? vectorLayers.map(l => `<option value="${escapeHtml(l.id)}">${escapeHtml(l.name)} (${l.featureCount})</option>`).join("")
    : `<option value="">(Carga al menos 2 capas vectoriales)</option>`;
  const srcSelect = document.querySelector<HTMLSelectElement>("#compare-source-select")!;
  const tgtSelect = document.querySelector<HTMLSelectElement>("#compare-target-select")!;
  const prevSrc = srcSelect.value;
  const prevTgt = tgtSelect.value;
  srcSelect.innerHTML = optionsHtml;
  tgtSelect.innerHTML = optionsHtml;
  if (vectorLayers.some(l => l.id === prevSrc)) srcSelect.value = prevSrc;
  if (vectorLayers.some(l => l.id === prevTgt)) tgtSelect.value = prevTgt;
  else if (vectorLayers.length >= 2) tgtSelect.value = vectorLayers[1].id;
}

function renderLayers(): void {
  const container = document.querySelector<HTMLDivElement>("#layer-list")!;
  document.querySelector<HTMLElement>("#layer-count")!.textContent = String(layers.length);
  if (!layers.length) {
    container.innerHTML = '<p class="hint">No hay capas cargadas.</p>';
  } else {
    container.innerHTML = layers.map((layer, index) => {
      const sha = layer.provenance.sha256 ? `${layer.provenance.sha256.slice(0, 10)}…` : "WMS/remoto";
      const badge = layer.wmsConfig ? "WMS" : `${layer.featureCount} ent.`;
      return `
        <div class="layer-card" data-layer-id="${escapeHtml(layer.id)}">
          <div class="layer-card-top">
            <label class="layer-row">
              <input class="layer-vis" type="checkbox" ${layer.visible ? "checked" : ""} />
              <span class="layer-swatch" style="background:${escapeHtml(layer.color)}"></span>
              <span><b>${escapeHtml(layer.name)}</b><small>${escapeHtml(layer.sourceType)} · ${escapeHtml(badge)} · ${escapeHtml(sha)}</small></span>
            </label>
          </div>
          <div class="layer-controls">
            <input class="layer-opacity" type="range" min="10" max="100" value="${Math.round(layer.opacity * 100)}" title="Opacidad" />
            <button class="mini-btn layer-up" ${index === 0 ? "disabled" : ""} title="Subir">↑</button>
            <button class="mini-btn layer-down" ${index === layers.length - 1 ? "disabled" : ""} title="Bajar">↓</button>
            ${layer.data ? '<button class="mini-btn layer-zoom" title="Encuadrar">⌖</button>' : ""}
            ${layer.data ? '<button class="mini-btn layer-analyze" title="Analizar geometrías">Σ</button>' : ""}
            <button class="mini-btn layer-info" title="Procedencia y precisión">i</button>
            <button class="mini-btn danger layer-remove" title="Quitar capa">×</button>
          </div>
        </div>
      `;
    }).join("");

    container.querySelectorAll<HTMLDivElement>(".layer-card").forEach(card => {
      const id = card.dataset.layerId!;
      const layer = layers.find(item => item.id === id);
      if (!layer) return;

      card.querySelector<HTMLInputElement>(".layer-vis")?.addEventListener("change", async ev => {
        layer.visible = (ev.target as HTMLInputElement).checked;
        layer.updatedAt = Date.now();
        await saveWorkspaceLayer(layer).catch(() => undefined);
        workspace.syncLayers(layers);
      });
      card.querySelector<HTMLInputElement>(".layer-opacity")?.addEventListener("input", async ev => {
        layer.opacity = Number((ev.target as HTMLInputElement).value) / 100;
        layer.updatedAt = Date.now();
        workspace.syncLayers(layers);
        await saveWorkspaceLayer(layer).catch(() => undefined);
      });
      card.querySelector<HTMLButtonElement>(".layer-up")?.addEventListener("click", () => void moveLayer(id, -1));
      card.querySelector<HTMLButtonElement>(".layer-down")?.addEventListener("click", () => void moveLayer(id, 1));
      card.querySelector<HTMLButtonElement>(".layer-zoom")?.addEventListener("click", () => {
        if (!workspace.zoomToLayer(id)) notify("La capa no tiene límites visibles.");
      });
      card.querySelector<HTMLButtonElement>(".layer-analyze")?.addEventListener("click", () => void analyzeLayer(layer));
      card.querySelector<HTMLButtonElement>(".layer-info")?.addEventListener("click", () => {
        const q = layer.provenance.quality;
        notify(
          `${layer.name} · Proveedor: ${layer.provenance.provider} · CRS: ${layer.provenance.sourceCrs} · ` +
          `Resolución: ${q.spatialResolution ?? "N/D"} · Precisión: ${q.positionalAccuracy ?? "No verificada"} · Licencia: ${layer.provenance.licence}`
        );
      });
      card.querySelector<HTMLButtonElement>(".layer-remove")?.addEventListener("click", async () => {
        layers = layers.filter(item => item.id !== id);
        await deleteWorkspaceLayer(id).catch(() => undefined);
        renderLayers();
        notify(`Capa '${layer.name}' retirada del proyecto (archivo original intacto).`);
      });
    });
  }
  workspace.syncLayers(layers);
  renderCompareSelectors();
  updateTopBadges();
}

async function moveLayer(layerId: string, delta: -1 | 1): Promise<void> {
  const index = layers.findIndex(item => item.id === layerId);
  const target = index + delta;
  if (index < 0 || target < 0 || target >= layers.length) return;
  [layers[index], layers[target]] = [layers[target], layers[index]];
  for (let i = 0; i < layers.length; i++) {
    layers[i].order = i;
    await saveWorkspaceLayer(layers[i]).catch(() => undefined);
  }
  renderLayers();
}

function renderReviewQueue(): void {
  const filter = document.querySelector<HTMLSelectElement>("#review-filter")!.value;
  const list = document.querySelector<HTMLDivElement>("#review-list")!;
  const filtered = filter === "all" ? reviewCandidates : reviewCandidates.filter(c => c.status === filter);
  document.querySelector<HTMLElement>("#review-count")!.textContent = String(reviewCandidates.length);
  updateTopBadges();

  if (!filtered.length) {
    list.innerHTML = '<p class="hint">No hay candidatos en esta vista.</p>';
    return;
  }

  list.innerHTML = filtered.slice(0, 30).map(item => {
    const label = String(item.feature.properties?.label ?? item.feature.properties?.name ?? item.feature.properties?.detected_class ?? item.feature.id ?? item.candidateId);
    const conf = item.confidence !== undefined ? ` · conf. ${Math.round(item.confidence * 100)}%` : "";
    const actions = item.status === "proposed"
      ? `<button class="mini-btn approve-btn">Aceptar</button><button class="mini-btn danger reject-btn">Rechazar</button>`
      : `<button class="mini-btn reopen-btn">Reabrir</button>`;
    return `
      <div class="job-card" data-cid="${escapeHtml(item.candidateId)}">
        <div class="job-title"><b>${escapeHtml(label)}</b><span>${escapeHtml(item.status)}</span></div>
        <div class="job-stage">${escapeHtml(item.sourceLabel)} · ${escapeHtml(item.provenance.evidenceClass)}${escapeHtml(conf)}</div>
        <div class="job-meta"><span>${escapeHtml(item.provenance.provider)}</span><div class="inline-row">${actions}</div></div>
      </div>
    `;
  }).join("");

  list.querySelectorAll<HTMLDivElement>(".job-card").forEach(card => {
    const cid = card.dataset.cid!;
    const candidate = reviewCandidates.find(c => c.candidateId === cid);
    if (!candidate) return;
    card.querySelector<HTMLButtonElement>(".approve-btn")?.addEventListener("click", async () => {
      const updated = decideReviewCandidate(candidate, "accepted", "Aceptado manualmente en EarthDetail Web");
      reviewCandidates = reviewCandidates.map(c => c.candidateId === cid ? updated : c);
      await saveReviewCandidate(updated).catch(() => undefined);
      renderReviewQueue();
      notify("Candidato aceptado (no se ha subido a OSM).");
    });
    card.querySelector<HTMLButtonElement>(".reject-btn")?.addEventListener("click", async () => {
      const updated = decideReviewCandidate(candidate, "rejected", "Rechazado manualmente");
      reviewCandidates = reviewCandidates.map(c => c.candidateId === cid ? updated : c);
      await saveReviewCandidate(updated).catch(() => undefined);
      renderReviewQueue();
      notify("Candidato rechazado.");
    });
    card.querySelector<HTMLButtonElement>(".reopen-btn")?.addEventListener("click", async () => {
      const updated = reopenReviewCandidate(candidate);
      reviewCandidates = reviewCandidates.map(c => c.candidateId === cid ? updated : c);
      await saveReviewCandidate(updated).catch(() => undefined);
      renderReviewQueue();
    });
  });
}

function renderPhotos(): void {
  const diag = document.querySelector<HTMLDivElement>("#photo-diagnostics")!;
  const list = document.querySelector<HTMLDivElement>("#photo-list")!;
  const publishBtn = document.querySelector<HTMLButtonElement>("#publish-cameras-layer-button")!;
  if (!projectPhotos.length) {
    diag.textContent = "Todavía no hay fotografías importadas en este proyecto.";
    list.innerHTML = "";
    publishBtn.disabled = true;
    return;
  }
  const altitude = Number(document.querySelector<HTMLInputElement>("#photo-altitude-agl")!.value) || 50;
  const report = analyzePhotoSet(projectPhotos, altitude);
  publishBtn.disabled = report.geotaggedPhotos === 0;
  diag.innerHTML = [
    `<strong>Preparación SfM: ${escapeHtml(report.sfmReadiness.toUpperCase())}</strong>`,
    `<div>Fotos: ${report.totalPhotos} · Con GPS EXIF: ${report.geotaggedPhotos} · Con focal: ${report.withFocalLength}</div>`,
    `<div>Pares solapados: ${report.overlapPairs.length} · Solape medio est.: ${Math.round(report.averageBestOverlap * 100)}%</div>`,
    ...report.diagnostics.map(line => `<div>• ${escapeHtml(line)}</div>`)
  ].join("");

  list.innerHTML = projectPhotos.slice(0, 20).map(photo => {
    const cam = [photo.exif.make, photo.exif.model].filter(Boolean).join(" ") || "Sin cámara EXIF";
    const gps = photo.hasGps
      ? `${photo.exif.gpsLatitude!.toFixed(5)}, ${photo.exif.gpsLongitude!.toFixed(5)}`
      : "Sin GPS";
    return `<div class="job-card"><div class="job-title"><b>${escapeHtml(photo.filename)}</b><span>${escapeHtml(gps)}</span></div><div class="job-stage">${escapeHtml(cam)} · ${photo.exif.focalLengthMm ? `${photo.exif.focalLengthMm} mm` : "Focal N/D"} · ${(photo.sizeBytes / 1024).toFixed(0)} KiB</div></div>`;
  }).join("");
}

function renderJobs(jobs: ProcessingJob[]): void {
  jobsCache = [...jobs].sort((a, b) => b.updatedAt - a.updatedAt);
  const jobList = document.querySelector<HTMLDivElement>("#job-list")!;
  document.querySelector<HTMLElement>("#job-count")!.textContent = String(jobsCache.length);
  if (!jobsCache.length) {
    jobList.innerHTML = '<p class="hint">Todavía no hay trabajos registrados.</p>';
    return;
  }
  jobList.innerHTML = jobsCache.slice(0, 8).map(job => {
    const label = job.kind === "geometry-analysis"
      ? "Análisis geométrico"
      : job.kind === "spatial-comparison"
        ? "Comparación espacial"
        : job.kind;
    const safeProgress = Number.isFinite(job.progress) ? Math.max(0, Math.min(100, Math.round(job.progress))) : 0;
    const cancel = job.status === "running"
      ? `<button class="job-cancel" data-job-id="${escapeHtml(job.id)}">Cancelar</button>`
      : "";
    return `<div class="job-card"><div class="job-title"><b>${escapeHtml(label)}</b><span>${escapeHtml(job.status)}</span></div><div class="job-stage">${escapeHtml(job.stage)}</div><div class="job-progress"><span style="width:${safeProgress}%"></span></div><div class="job-meta"><span>${safeProgress}%</span>${cancel}</div></div>`;
  }).join("");
  jobList.querySelectorAll<HTMLButtonElement>(".job-cancel").forEach(btn => {
    btn.addEventListener("click", () => {
      if (btn.dataset.jobId) jobRunner.cancel(btn.dataset.jobId);
    });
  });
}

async function refreshJobs(): Promise<void> {
  renderJobs(await listJobs());
}

async function analyzeLayer(layer: WorkspaceLayer): Promise<void> {
  if (!layer.data) return;
  const snapshot = layer.data;
  const jobId = `geometry-${Date.now()}-${++jobSequence}`;
  type GeometryAnalysisResult = {
    featureCount: number;
    geometryTypes: Record<string, number>;
    metrics: { lengthMeters: number; areaSquareMeters: number; vertexCount: number };
  };
  const job = createJob<{ layerId: string; featureCount: number }, GeometryAnalysisResult>(
    jobId,
    "geometry-analysis",
    { layerId: layer.id, featureCount: snapshot.features.length }
  );
  await saveJob(job);
  await refreshJobs();
  const result = await jobRunner.run(job, async (_input, context) => {
    const worker = new Worker(new URL("./geometry.worker.ts", import.meta.url), { type: "module" });
    return await new Promise<GeometryAnalysisResult>((resolve, reject) => {
      let settled = false;
      let progressChain = Promise.resolve();
      const cleanup = () => {
        if (settled) return;
        settled = true;
        context.signal.removeEventListener("abort", onAbort);
        worker.terminate();
      };
      const onAbort = () => {
        worker.postMessage({ type: "cancel", id: job.id });
        cleanup();
        reject(new DOMException("Cancelled", "AbortError"));
      };
      context.signal.addEventListener("abort", onAbort, { once: true });
      worker.addEventListener("message", (event: MessageEvent) => {
        const message = event.data;
        if (message.id !== job.id || settled) return;
        if (message.type === "progress") {
          progressChain = progressChain.then(async () => {
            if (settled || context.signal.aborted) return;
            await context.reportProgress(message.progress, message.stage);
            await refreshJobs();
          }).catch(err => { cleanup(); reject(err); });
        } else if (message.type === "completed") {
          progressChain.then(() => {
            if (settled) return;
            cleanup();
            resolve(message.result as GeometryAnalysisResult);
          }).catch(err => { cleanup(); reject(err); });
        } else if (message.type === "cancelled") {
          cleanup();
          reject(new DOMException("Cancelled", "AbortError"));
        } else if (message.type === "failed") {
          cleanup();
          reject(new Error(message.error ?? "Falló el análisis geométrico."));
        }
      });
      worker.addEventListener("error", ev => { cleanup(); reject(new Error(ev.message || "Falló el worker GIS.")); });
      worker.postMessage({ type: "start", id: job.id, data: snapshot, chunkSize: 500 });
    });
  });
  await refreshJobs();
  if (result.status === "completed" && result.result) {
    const m = result.result.metrics;
    const areaHa = (m.areaSquareMeters / 10000).toLocaleString("es-ES", { maximumFractionDigits: 2 });
    const lenM = m.lengthMeters.toLocaleString("es-ES", { maximumFractionDigits: 1 });
    notify(`${layer.name}: ${result.result.featureCount} entidades · ${areaHa} ha · ${lenM} m (longitud/perímetro) · ${m.vertexCount} vértices.`);
  } else if (result.status === "failed") {
    notify(result.error ?? "Error en el análisis geométrico.");
  }
}

async function runComparison(): Promise<void> {
  const srcId = document.querySelector<HTMLSelectElement>("#compare-source-select")!.value;
  const tgtId = document.querySelector<HTMLSelectElement>("#compare-target-select")!.value;
  const sourceLayer = layers.find(l => l.id === srcId && l.data);
  const targetLayer = layers.find(l => l.id === tgtId && l.data);
  if (!sourceLayer || !targetLayer || sourceLayer.id === targetLayer.id) {
    notify("Selecciona dos capas vectoriales distintas para comparar.");
    return;
  }

  const minOverlap = Number(document.querySelector<HTMLInputElement>("#compare-overlap")!.value);
  const maxDist = Number(document.querySelector<HTMLInputElement>("#compare-distance")!.value);
  const useExactPolygonIoU = document.querySelector<HTMLInputElement>("#compare-exact-iou")!.checked;
  const requireSameSemanticCategory = document.querySelector<HTMLInputElement>("#compare-semantic-match")!.checked;

  activeComparisonWorker?.terminate();
  activeComparisonWorker = null;
  const id = ++comparisonSequence;
  const button = document.querySelector<HTMLButtonElement>("#compare-button")!;
  button.disabled = true;
  button.textContent = "Comparando en Worker…";

  const job = createJob<{ source: string; target: string }, FeatureComparison>(`compare-${Date.now()}-${++jobSequence}`, "spatial-comparison", {
    source: sourceLayer.name,
    target: targetLayer.name
  });
  await saveJob(job);
  await refreshJobs();

  try {
    const jobResult = await jobRunner.run(job, async (_input, context) => {
      const worker = new Worker(new URL("./comparison.worker.ts", import.meta.url), { type: "module" });
      activeComparisonWorker = worker;
      return await new Promise<FeatureComparison>((resolve, reject) => {
        const cleanup = () => {
          context.signal.removeEventListener("abort", onAbort);
          if (activeComparisonWorker === worker) activeComparisonWorker = null;
          worker.terminate();
        };
        const onAbort = () => {
          cleanup();
          reject(new DOMException("Cancelled", "AbortError"));
        };
        context.signal.addEventListener("abort", onAbort, { once: true });
        worker.addEventListener("message", (event: MessageEvent) => {
          if (event.data.id !== id) return;
          cleanup();
          if (event.data.ok) resolve(event.data.result as FeatureComparison);
          else reject(new Error(event.data.error ?? "Falló la comparación espacial."));
        });
        worker.addEventListener("error", ev => { cleanup(); reject(new Error(ev.message || "Falló el worker de comparación.")); });
        worker.postMessage({
          id,
          source: sourceLayer.data,
          target: targetLayer.data,
          options: {
            minimumBoundsOverlap: minOverlap,
            maximumCentroidDistanceMeters: maxDist,
            useExactPolygonIoU,
            requireSameSemanticCategory
          }
        });
      });
    });
    await refreshJobs();
    if (id !== comparisonSequence || jobResult.status !== "completed" || !jobResult.result) {
      if (jobResult.status === "failed") notify(jobResult.error ?? "Error al comparar.");
      return;
    }

    const result = jobResult.result;
    const srcFeatures = sourceLayer.data!.features;
    const tgtFeatures = targetLayer.data!.features;
    workspace.setComparisonOverlay(
      { type: "FeatureCollection", features: result.sourceOnly.map(i => srcFeatures[i]).filter(Boolean) },
      { type: "FeatureCollection", features: result.targetOnly.map(i => tgtFeatures[i]).filter(Boolean) },
      { type: "FeatureCollection", features: result.matches.map(m => srcFeatures[m.sourceIndex]).filter(Boolean) },
      { type: "FeatureCollection", features: result.ambiguousSource.map(i => srcFeatures[i]).filter(Boolean) }
    );
    latestComparison = { result, sourceLayer, targetLayer };
    const discrepancyTotal = result.sourceOnly.length + result.targetOnly.length + result.ambiguousSource.length;
    document.querySelector<HTMLDivElement>("#comparison-summary")!.textContent =
      `Coincidencias: ${result.matches.length} · Solo A: ${result.sourceOnly.length} · Solo B: ${result.targetOnly.length} · Ambiguas: ${result.ambiguousSource.length}`;
    document.querySelector<HTMLButtonElement>("#export-comparison-button")!.disabled = discrepancyTotal === 0;
    document.querySelector<HTMLButtonElement>("#queue-discrepancies-button")!.disabled = discrepancyTotal === 0;
    document.querySelector<HTMLButtonElement>("#clear-comparison-button")!.disabled = false;
    notify("Comparación completada en segundo plano.");
  } finally {
    if (id === comparisonSequence) {
      button.disabled = false;
      button.textContent = "Comparar capas seleccionadas";
    }
  }
}

// Tab switching
document.querySelectorAll<HTMLButtonElement>(".tab-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    activeTab = btn.dataset.tab as TabId;
    document.querySelectorAll(".tab-btn").forEach(b => b.classList.toggle("active", b === btn));
    document.querySelectorAll(".tab-panel").forEach(p => p.classList.toggle("active", p.id === `tab-${activeTab}`));
  });
});

// Zone controls
document.querySelector<HTMLSelectElement>("#zone-select")!.addEventListener("change", async ev => {
  activeProject.activeZoneId = (ev.target as HTMLSelectElement).value;
  activeProject.updatedAt = Date.now();
  await saveWorkspaceProject(activeProject).catch(() => undefined);
  renderZones();
});

document.querySelector<HTMLButtonElement>("#zoom-zone-button")!.addEventListener("click", () => {
  const zone = getActiveZone();
  if (zone) workspace.fitBounds(zone.bounds);
});

document.querySelector<HTMLButtonElement>("#add-zone-button")!.addEventListener("click", async () => {
  try {
    const zoneId = validateSafeIdentifier(document.querySelector<HTMLInputElement>("#new-zone-id")!.value, "ID de zona");
    const name = document.querySelector<HTMLInputElement>("#new-zone-name")!.value.trim();
    if (!name) throw new Error("El nombre de la zona es obligatorio.");
    const rawBounds = document.querySelector<HTMLInputElement>("#new-zone-bounds")!.value
      .split(",")
      .map(part => Number(part.trim()));
    const bounds = validateWgs84Bounds(rawBounds as Wgs84Bounds);
    const existing = activeProject.zones.find(z => z.zoneId === zoneId);
    const record = {
      zoneId,
      name,
      bounds,
      status: existing?.status ?? ("planned" as const),
      notes: existing?.notes ?? "",
      updatedAt: new Date().toISOString()
    };
    activeProject.zones = [...activeProject.zones.filter(z => z.zoneId !== zoneId), record];
    activeProject.activeZoneId = zoneId;
    activeProject.updatedAt = Date.now();
    await saveWorkspaceProject(activeProject);
    renderZones();
    workspace.fitBounds(bounds);
    notify(`Zona '${name}' guardada acumulativamente.`);
  } catch (error) {
    notify(error instanceof Error ? error.message : "No se pudo guardar la zona.");
  }
});

// Import local GeoJSON layer
document.querySelector<HTMLButtonElement>("#import-geojson-button")!.addEventListener("click", () => {
  document.querySelector<HTMLInputElement>("#geojson-file-input")!.click();
});

document.querySelector<HTMLInputElement>("#geojson-file-input")!.addEventListener("change", async ev => {
  const input = ev.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;
  try {
    notify(`Validando '${file.name}' en Web Worker…`);
    const [geojson, bytes] = await Promise.all([importGeoJSONInWorker(file), file.arrayBuffer()]);
    const digest = await sha256Hex(bytes);
    const assetKey = `raw-${digest.slice(0, 16)}.geojson`;
    await assetStore.put(assetKey, bytes).catch(() => assetKey);
    const now = Date.now();
    const layer: WorkspaceLayer = {
      id: `layer-${now}-${Math.random().toString(36).slice(2, 7)}`,
      projectId: activeProject.id,
      zoneId: activeProject.activeZoneId,
      name: file.name.replace(/\.(geo)?json$/i, ""),
      sourceType: "geojson",
      visible: true,
      opacity: 0.9,
      order: layers.length,
      color: LAYER_PALETTE[layers.length % LAYER_PALETTE.length],
      isSynthetic: false,
      featureCount: geojson.features.length,
      rawAssetKey: assetKey,
      provenance: {
        provider: "Importación local del usuario",
        product: file.name,
        licence: "Por verificar por el usuario",
        attribution: file.name,
        acquiredAt: new Date(now).toISOString(),
        sourceCrs: "EPSG:4326",
        sha256: digest,
        evidenceClass: "observed",
        quality: {
          positionalAccuracy: "No verificada automáticamente",
          limitations: ["Archivo local validado estructuralmente (RFC 7946 / WGS84); no se modificó el original."]
        },
        processing: [`Importado (${file.size} bytes) con SHA-256 ${digest.slice(0, 12)}…`]
      },
      data: geojson,
      createdAt: now,
      updatedAt: now
    };
    layers.push(layer);
    await saveWorkspaceLayer(layer);
    renderLayers();
    workspace.zoomToLayer(layer.id);
    notify(`Capa '${layer.name}' cargada (${geojson.features.length} entidades · SHA-256 verificado).`);
  } catch (error) {
    notify(error instanceof Error ? error.message : "No se pudo importar el GeoJSON.");
  } finally {
    input.value = "";
  }
});

// Sources tab actions
async function addPnoaPresetLayer(presetIndex: number): Promise<void> {
  const preset = PNOA_PRESETS[presetIndex];
  const existing = layers.find(l => l.id === preset.id);
  if (existing) {
    existing.visible = !existing.visible;
    await saveWorkspaceLayer(existing).catch(() => undefined);
    renderLayers();
    notify(`${preset.name}: ${existing.visible ? "visible" : "oculta"}.`);
    return;
  }
  const now = Date.now();
  const layer: WorkspaceLayer = {
    id: preset.id,
    projectId: activeProject.id,
    zoneId: activeProject.activeZoneId,
    name: preset.name,
    sourceType: "pnoa-wms",
    visible: true,
    opacity: 0.85,
    order: layers.length,
    color: "#67d7e8",
    isSynthetic: false,
    featureCount: 0,
    provenance: { ...preset.provenance, acquiredAt: new Date(now).toISOString() },
    wmsConfig: preset.wmsConfig,
    createdAt: now,
    updatedAt: now
  };
  layers.push(layer);
  await saveWorkspaceLayer(layer).catch(() => undefined);
  renderLayers();
  notify(`Capa WMS '${preset.name}' añadida al mapa.`);
}

document.querySelector<HTMLButtonElement>("#add-pnoa-ma-button")!.addEventListener("click", () => void addPnoaPresetLayer(0));
document.querySelector<HTMLButtonElement>("#add-pnoa-hist-button")!.addEventListener("click", () => void addPnoaPresetLayer(1));

document.querySelector<HTMLButtonElement>("#inspect-pnoa-button")!.addEventListener("click", async () => {
  const out = document.querySelector<HTMLDivElement>("#source-output")!;
  out.textContent = "Consultando GetCapabilities PNOA…";
  const res = await inspectPnoaCapabilities();
  out.textContent = res.ok
    ? `PNOA WMS OK · Capas anunciadas (${res.layerNames.length}): ${res.layerNames.slice(0, 6).join(", ")}`
    : res.error ?? "No se pudo inspeccionar PNOA WMS.";
});

document.querySelector<HTMLButtonElement>("#query-osm-button")!.addEventListener("click", async () => {
  const zone = getActiveZone();
  const out = document.querySelector<HTMLDivElement>("#source-output")!;
  if (!zone) return;
  out.textContent = `Consultando Overpass API (solo lectura) para ${zone.name}…`;
  try {
    const acquired = await queryOverpassOsm(zone.bounds);
    const assetKey = `raw-osm-${zone.zoneId}-${acquired.rawSha256.slice(0, 12)}.json`;
    await assetStore.put(assetKey, new TextEncoder().encode(acquired.rawJson)).catch(() => assetKey);
    const now = Date.now();
    const layer: WorkspaceLayer = {
      id: `layer-osm-${now}`,
      projectId: activeProject.id,
      zoneId: zone.zoneId,
      name: `OSM ${zone.name} (${new Date(now).toISOString().slice(0, 10)})`,
      sourceType: "osm-overpass",
      visible: true,
      opacity: 0.9,
      order: layers.length,
      color: LAYER_PALETTE[layers.length % LAYER_PALETTE.length],
      isSynthetic: false,
      featureCount: acquired.geojson.features.length,
      rawAssetKey: assetKey,
      provenance: acquired.provenance,
      data: acquired.geojson,
      createdAt: now,
      updatedAt: now
    };
    layers.push(layer);
    await saveWorkspaceLayer(layer);
    renderLayers();
    workspace.zoomToLayer(layer.id);
    out.textContent =
      `OSM OK (${acquired.geojson.features.length} entidades: ${acquired.counts.buildings} edificios, ` +
      `${acquired.counts.roads} carreteras, ${acquired.counts.paths} caminos, ${acquired.counts.water} agua). ` +
      `SHA-256: ${acquired.rawSha256.slice(0, 16)}…` +
      (acquired.remarkWarning ? ` · AVISO: ${acquired.remarkWarning}` : "");
    notify("Snapshot OSM guardado y cargado como capa independiente.");
  } catch (error) {
    out.textContent = error instanceof Error ? error.message : "Falló la consulta a Overpass.";
  }
});

document.querySelector<HTMLButtonElement>("#inspect-catastro-button")!.addEventListener("click", async () => {
  const zone = getActiveZone();
  const out = document.querySelector<HTMLDivElement>("#source-output")!;
  if (!zone) return;
  const theme = document.querySelector<HTMLSelectElement>("#catastro-theme")!.value as CatastroTheme;
  out.textContent = `Comprobando Catastro INSPIRE (${theme})…`;
  const res = await inspectCatastroForBounds(theme, zone.bounds);
  out.innerHTML = [
    `<div><strong>Catastro ${escapeHtml(theme)}</strong> · EPSG sugerido: ${res.suggestedEpsg ?? "Fuera de España"} · Área: ${res.areaKm2.toFixed(2)} km²</div>`,
    `<div>${escapeHtml(res.guidance)}</div>`,
    res.boundedGetFeatureUrl
      ? `<div><a href="${escapeHtml(res.boundedGetFeatureUrl)}" target="_blank" rel="noopener noreferrer">Abrir petición oficial acotada GML (WFS 2.0.0)</a></div>`
      : ""
  ].join("");
});

document.querySelector<HTMLButtonElement>("#inspect-overture-button")!.addEventListener("click", async () => {
  const zone = getActiveZone();
  const out = document.querySelector<HTMLDivElement>("#source-output")!;
  if (!zone) return;
  out.textContent = "Consultando catálogo STAC de Overture Maps…";
  const res = await discoverOvertureForBounds(zone.bounds);
  out.textContent = res.guidance;
});

// Compare tab actions
document.querySelector<HTMLButtonElement>("#compare-button")!.addEventListener("click", () => void runComparison());

document.querySelector<HTMLButtonElement>("#export-comparison-button")!.addEventListener("click", () => {
  if (!latestComparison?.sourceLayer.data || !latestComparison.targetLayer.data) return;
  const fc = buildDiscrepancyCollection(
    latestComparison.sourceLayer.data,
    latestComparison.targetLayer.data,
    latestComparison.result,
    { sourceName: latestComparison.sourceLayer.name, targetName: latestComparison.targetLayer.name }
  );
  if (!fc.features.length) {
    notify("No hay discrepancias para exportar.");
    return;
  }
  downloadJsonFile(`earthdetail-discrepancies-${Date.now()}.geojson`, fc, "application/geo+json;charset=utf-8");
  notify(`Exportadas ${fc.features.length} discrepancias GeoJSON.`);
});

document.querySelector<HTMLButtonElement>("#queue-discrepancies-button")!.addEventListener("click", async () => {
  if (!latestComparison?.sourceLayer.data || !latestComparison.targetLayer.data) return;
  const fc = buildDiscrepancyCollection(
    latestComparison.sourceLayer.data,
    latestComparison.targetLayer.data,
    latestComparison.result,
    { sourceName: latestComparison.sourceLayer.name, targetName: latestComparison.targetLayer.name }
  );
  const existingIds = new Set(reviewCandidates.map(c => c.candidateId));
  let added = 0;
  for (const feature of fc.features) {
    const status = String(feature.properties?._earthdetail?.status ?? "discrepancy");
    const originLayer = status === "target_only" ? latestComparison.targetLayer : latestComparison.sourceLayer;
    const candidate = await createReviewCandidate({
      projectId: activeProject.id,
      zoneId: activeProject.activeZoneId,
      sourceLayerId: originLayer.id,
      sourceLabel: `comparación (${status}): ${originLayer.name}`,
      feature,
      provenance: originLayer.provenance,
      note: `Discrepancia detectada comparando '${latestComparison.sourceLayer.name}' vs '${latestComparison.targetLayer.name}'`
    });
    if (existingIds.has(candidate.candidateId)) continue;
    existingIds.add(candidate.candidateId);
    reviewCandidates.unshift(candidate);
    await saveReviewCandidate(candidate);
    added++;
  }
  renderReviewQueue();
  notify(`Añadidos ${added} candidato(s) nuevos a la cola de revisión humana.`);
});

document.querySelector<HTMLButtonElement>("#clear-comparison-button")!.addEventListener("click", () => {
  comparisonSequence++;
  activeComparisonWorker?.terminate();
  activeComparisonWorker = null;
  workspace.clearComparisonOverlay();
  latestComparison = null;
  document.querySelector<HTMLDivElement>("#comparison-summary")!.textContent = "Overlay de comparación limpiado.";
  document.querySelector<HTMLButtonElement>("#export-comparison-button")!.disabled = true;
  document.querySelector<HTMLButtonElement>("#queue-discrepancies-button")!.disabled = true;
  document.querySelector<HTMLButtonElement>("#clear-comparison-button")!.disabled = true;
});

// Review tab actions
document.querySelector<HTMLSelectElement>("#review-filter")!.addEventListener("change", renderReviewQueue);

document.querySelector<HTMLButtonElement>("#export-accepted-button")!.addEventListener("click", () => {
  const exported = buildAcceptedCandidatesExport(reviewCandidates);
  if (!exported.features.length) {
    notify("No hay candidatos aceptados para exportar.");
    return;
  }
  downloadJsonFile(`earthdetail-accepted-${activeProject.activeZoneId}.geojson`, exported, "application/geo+json;charset=utf-8");
  notify(`Exportados ${exported.features.length} candidato(s) aceptados (solo revisión humana).`);
});

document.querySelector<HTMLButtonElement>("#send-extension-button")!.addEventListener("click", () => {
  const msg = dispatchApprovedProposalsToExtension(activeProject.id, activeProject.activeZoneId, reviewCandidates);
  if (!msg.payload.approvedCount) {
    notify("Acepta al menos un candidato antes de transferirlo a la extensión OSM/Rapid.");
    return;
  }
  notify(`Transferidos ${msg.payload.approvedCount} candidato(s) aprobados al puente de extensión (solo lectura; sin subida automática).`);
});

// Photogrammetry tab actions
document.querySelector<HTMLButtonElement>("#import-photos-button")!.addEventListener("click", () => {
  document.querySelector<HTMLInputElement>("#photo-file-input")!.click();
});

document.querySelector<HTMLInputElement>("#photo-altitude-agl")!.addEventListener("change", renderPhotos);

document.querySelector<HTMLInputElement>("#photo-file-input")!.addEventListener("change", async ev => {
  const input = ev.target as HTMLInputElement;
  const files = Array.from(input.files ?? []);
  if (!files.length) return;
  const altitude = Number(document.querySelector<HTMLInputElement>("#photo-altitude-agl")!.value) || 50;
  let importedCount = 0;
  for (const file of files) {
    const buffer = await file.arrayBuffer();
    const digest = await sha256Hex(buffer);
    const exif = parseJpegExif(buffer);
    const hasGps = typeof exif.gpsLatitude === "number" && typeof exif.gpsLongitude === "number";
    const opfsKey = `photo-${digest.slice(0, 16)}.jpg`;
    await assetStore.put(opfsKey, buffer).catch(() => opfsKey);
    const record: PhotoAssetRecord = {
      id: `photo-${digest.slice(0, 16)}`,
      projectId: activeProject.id,
      zoneId: activeProject.activeZoneId,
      filename: file.name,
      mimeType: file.type || "image/jpeg",
      sizeBytes: file.size,
      sha256: digest,
      opfsKey,
      exif,
      hasGps,
      estimatedGroundFootprintMeters: estimateGroundFootprintMeters(
        exif.focalLength35mm ?? (exif.focalLengthMm ? exif.focalLengthMm * 1.5 : undefined),
        altitude
      ),
      warnings: hasGps ? [] : ["Sin coordenadas GPS EXIF"],
      importedAt: new Date().toISOString()
    };
    projectPhotos = [...projectPhotos.filter(p => p.id !== record.id), record];
    await savePhotoAsset(record);
    importedCount++;
  }
  input.value = "";
  renderPhotos();
  notify(`Importadas ${importedCount} fotografía(s) con análisis EXIF/GPS local.`);
});

document.querySelector<HTMLButtonElement>("#publish-cameras-layer-button")!.addEventListener("click", async () => {
  const altitude = Number(document.querySelector<HTMLInputElement>("#photo-altitude-agl")!.value) || 50;
  const report = analyzePhotoSet(projectPhotos, altitude);
  if (!report.cameraGeoJSON.features.length) {
    notify("No hay fotografías con GPS EXIF para mostrar en el mapa.");
    return;
  }
  const now = Date.now();
  const layer: WorkspaceLayer = {
    id: `layer-cameras-${activeProject.id}`,
    projectId: activeProject.id,
    zoneId: activeProject.activeZoneId,
    name: `Estaciones fotogramétricas (${report.geotaggedPhotos} fotos)`,
    sourceType: "photogrammetry-cameras",
    visible: true,
    opacity: 0.95,
    order: layers.length,
    color: "#f2c14e",
    isSynthetic: false,
    featureCount: report.cameraGeoJSON.features.length,
    provenance: {
      provider: "Fotografías locales del usuario",
      product: "Estaciones de cámara EXIF/GPS (Fotogrametría etapas 1–2)",
      licence: "Propiedad del usuario",
      attribution: "Conjunto fotográfico local",
      acquiredAt: new Date(now).toISOString(),
      sourceCrs: "EPSG:4326",
      evidenceClass: "observed",
      quality: {
        positionalAccuracy: "Precisión GNSS EXIF de cámara/dron (sin puntos de control RTK)",
        reconstructionQuality: `Preparación SfM: ${report.sfmReadiness} (solape medio est. ${Math.round(report.averageBestOverlap * 100)}%)`,
        limitations: report.diagnostics
      },
      processing: ["Extracción binaria local de metadatos EXIF/GPS y cálculo de solape estimado"]
    },
    data: report.cameraGeoJSON,
    createdAt: now,
    updatedAt: now
  };
  layers = [...layers.filter(l => l.id !== layer.id), layer];
  await saveWorkspaceLayer(layer);
  renderLayers();
  workspace.zoomToLayer(layer.id);
  notify("Capa de estaciones de cámara añadida al mapa.");
});

// AI API adapter tab actions
document.querySelector<HTMLButtonElement>("#ai-run-button")!.addEventListener("click", async () => {
  const statusEl = document.querySelector<HTMLDivElement>("#ai-status")!;
  const runBtn = document.querySelector<HTMLButtonElement>("#ai-run-button")!;
  const stopBtn = document.querySelector<HTMLButtonElement>("#ai-stop-button")!;
  const zone = getActiveZone();
  if (!zone) return;

  try {
    const endpointUrl = document.querySelector<HTMLInputElement>("#ai-endpoint")!.value.trim();
    const model = document.querySelector<HTMLInputElement>("#ai-model")!.value.trim() || "geo-detect-v1";
    const cost = Number(document.querySelector<HTMLInputElement>("#ai-cost")!.value) || 0;
    const cap = Number(document.querySelector<HTMLInputElement>("#ai-cap")!.value) || 0;
    const apiKey = document.querySelector<HTMLInputElement>("#ai-key")!.value.trim() || undefined;
    const consentSend = document.querySelector<HTMLInputElement>("#ai-consent-send")!.checked;
    const consentPhotos = document.querySelector<HTMLInputElement>("#ai-consent-photos")!.checked;

    aiRunner.setMaxSessionUsd(cap);
    const adapter = new GenericVisionAPIAdapter({
      id: "custom-https-vision",
      displayName: new URL(endpointUrl).hostname,
      endpointUrl,
      model,
      modelVersion: "api-v1",
      pricingTier: cost === 0 ? "free" : "low-cost",
      costPerRequestUsd: cost,
      apiKey
    });

    activeAiAbort = new AbortController();
    runBtn.disabled = true;
    stopBtn.disabled = false;
    statusEl.textContent = "Ejecutando detección IA a través del adaptador externo…";

    const response = await aiRunner.runDetection(
      adapter,
      {
        zoneId: zone.zoneId,
        bounds: zone.bounds,
        targetClasses: DEFAULT_AI_DETECTION_CLASSES.map(c => c.id),
        sourceImageryLabel: "PNOA / capa de referencia de zona activa",
        sourceImageryDate: new Date().toISOString().slice(0, 10),
        containsPrivateUserData: false,
        containsUserPhotos: false
      },
      {
        granted: consentSend,
        providerId: adapter.id,
        grantedAt: new Date().toISOString(),
        allowsPrivateUserData: false,
        allowsUserPhotos: consentPhotos
      },
      activeAiAbort.signal
    );

    let queued = 0;
    for (const det of response.detections) {
      const candidate = await createReviewCandidate({
        projectId: activeProject.id,
        zoneId: zone.zoneId,
        sourceLayerId: `ai-${response.providerId}`,
        sourceLabel: `IA ${response.model} (${det.targetClass})`,
        feature: det.feature,
        provenance: det.provenance,
        confidence: det.confidence,
        note: "Propuesta automática IA enviada a revisión humana obligatoria"
      });
      if (!reviewCandidates.some(c => c.candidateId === candidate.candidateId)) {
        reviewCandidates.unshift(candidate);
        await saveReviewCandidate(candidate);
        queued++;
      }
    }
    renderReviewQueue();
    const spend = aiRunner.getSpendingState();
    statusEl.textContent =
      `Detección completada: ${response.detections.length} hallazgo(s), ${queued} enviado(s) a Revisión. ` +
      `Gasto sesión: $${spend.spentSessionUsd.toFixed(4)} / $${spend.maxSessionUsd.toFixed(4)}.`;
    notify(`IA completada: ${queued} candidato(s) añadidos a revisión humana.`);
  } catch (error) {
    statusEl.textContent = error instanceof Error ? error.message : "No se pudo ejecutar el adaptador de IA.";
  } finally {
    activeAiAbort = null;
    runBtn.disabled = false;
    stopBtn.disabled = true;
  }
});

document.querySelector<HTMLButtonElement>("#ai-stop-button")!.addEventListener("click", () => {
  activeAiAbort?.abort();
  notify("Solicitud de detención enviada al adaptador IA.");
});

// Topbar save & export bundle
document.querySelector<HTMLButtonElement>("#save-button")!.addEventListener("click", async () => {
  try {
    activeProject.updatedAt = Date.now();
    await saveWorkspaceProject(activeProject);
    for (const layer of layers) await saveWorkspaceLayer(layer);
    notify("Proyecto, zonas y capas guardados localmente en IndexedDB.");
  } catch (error) {
    notify(error instanceof Error ? error.message : "Error al guardar el estado local.");
  }
});

document.querySelector<HTMLButtonElement>("#export-bundle-button")!.addEventListener("click", () => {
  const bundle = buildPortableProjectBundle(activeProject, layers, reviewCandidates, projectPhotos);
  downloadJsonFile(`earthdetail-project-${activeProject.id}.json`, bundle);
  notify("Paquete portable del proyecto exportado.");
});

async function renderHardwarePanel(): Promise<void> {
  const panel = document.querySelector<HTMLDivElement>("#hardware-panel")!;
  const profile = await detectHardwareProfile();
  const storageTag = document.querySelector<HTMLSpanElement>("#storage-backend-tag")!;
  storageTag.textContent = assetStore.backend === "opfs" ? "OPFS + IndexedDB" : "IndexedDB (OPFS no disp.)";

  const quotaMb = profile.storageQuotaBytes ? `${Math.round(profile.storageQuotaBytes / (1024 * 1024))} MiB` : "N/D";
  const usageMb = profile.storageUsageBytes ? `${(profile.storageUsageBytes / (1024 * 1024)).toFixed(1)} MiB` : "0 MiB";
  const rows: Array<[string, string, boolean]> = [
    ["CPU / Concurrencia", `${profile.cpuThreads ?? "?"} hilos (pool rec. ${profile.recommendedConcurrency})`, profile.webWorkers],
    ["RAM aproximada", profile.deviceMemoryGb ? `~${profile.deviceMemoryGb} GiB` : "No expuesta por navegador", true],
    ["WebAssembly", profile.webAssembly ? "Soportado" : "No disponible", profile.webAssembly],
    ["WebGL (render 2D/3D)", profile.webgl ? "Disponible" : "No disponible", profile.webgl],
    ["WebGPU (adaptador)", profile.webgpu.adapterAvailable ? "Adaptador listo" : "No disponible (fallback CPU)", profile.webgpu.adapterAvailable],
    ["IndexedDB + Web Locks", profile.indexedDB ? (profile.webLocks ? "Activos" : "IndexedDB sin Web Locks") : "No disponible", profile.indexedDB],
    ["OPFS (binarios grandes)", profile.opfs ? "Disponible" : "Fallback en memoria", profile.opfs],
    ["Cuota almacenamiento", `${usageMb} / ${quotaMb}`, profile.indexedDB]
  ];
  panel.innerHTML = rows.map(([label, value, ok]) =>
    `<div class="capability"><span>${escapeHtml(label)}</span><b class="${ok ? "available" : "unavailable"}">${escapeHtml(value)}</b></div>`
  ).join("");
}

async function bootstrap(): Promise<void> {
  try {
    const projects = await listWorkspaceProjects();
    if (projects.length) {
      activeProject = projects[0];
    } else {
      activeProject = createDefaultAzabalProject();
      await saveWorkspaceProject(activeProject);
    }
    layers = await listProjectLayers(activeProject.id);
    if (!layers.length) {
      const demo = createSyntheticDemoLayer(activeProject.id);
      layers = [demo];
      await saveWorkspaceLayer(demo);
    }
    reviewCandidates = await listReviewCandidates(activeProject.id);
    projectPhotos = await listProjectPhotos(activeProject.id);
    const recoveredJobs = await recoverInterruptedJobs();
    renderJobs(recoveredJobs);
  } catch {
    layers = [createSyntheticDemoLayer(activeProject.id)];
    notify("Almacenamiento local restringido; operando en memoria de sesión.");
  }

  renderZones();
  renderLayers();
  renderReviewQueue();
  renderPhotos();
  const zone = getActiveZone();
  if (zone) workspace.fitBounds(zone.bounds);
  void renderHardwarePanel();
}

void bootstrap();
