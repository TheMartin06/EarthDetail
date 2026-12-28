import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "./style.css";
import { loadProject, saveProject, type StoredProject } from "./project-store";
import { createJob, type ProcessingJob } from "./job-model";
import { LocalJobRunner } from "./job-runner";
import { listJobs, recoverInterruptedJobs, saveJob } from "./job-store";
import type { FeatureComparison } from "./feature-comparison";
import { buildDiscrepancyCollection } from "./comparison-export";

const PROJECT_ID = "azabal-pilot";
const jobRunner = new LocalJobRunner();
const MAX_GEOJSON_BYTES = 100 * 1024 * 1024;

let importSequence = 0;
let latestPrimaryImportId = 0;
let latestCompareImportId = 0;
let jobSequence = 0;
let toastTimer: number | null = null;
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
  const handleFailure = (message: string) => {
    for (const pending of pendingImports.values()) pending.reject(new Error(message));
    pendingImports.clear();
    worker.terminate();
    geojsonWorker = null;
  };
  worker.addEventListener("error", () => handleFailure("El trabajador de importación ha fallado."));
  worker.addEventListener("messageerror", () => handleFailure("No se pudo deserializar la respuesta del trabajador de importación."));
  return worker;
}

let geojsonWorker: Worker | null = null;

function importGeoJSON(file: File): Promise<GeoJSON.FeatureCollection> {
  if (file.size > MAX_GEOJSON_BYTES) {
    return Promise.reject(new Error("El archivo supera el límite inicial de 100 MiB."));
  }
  const id = ++importSequence;
  if (!geojsonWorker) geojsonWorker = createGeoJSONWorker();
  const activeWorker = geojsonWorker;
  return new Promise((resolve, reject) => {
    pendingImports.set(id, { resolve, reject });
    activeWorker.postMessage({ id, file });
  });
}

const sample: GeoJSON.FeatureCollection = {
  type: "FeatureCollection",
  features: [{
    type: "Feature",
    id: "synthetic-1",
    properties: { class: "building", synthetic: true, label: "Edificio de ejemplo" },
    geometry: {
      type: "Polygon",
      coordinates: [[
        [-6.3001, 40.2974], [-6.3000, 40.2974], [-6.3000, 40.2975],
        [-6.3001, 40.2975], [-6.3001, 40.2974]
      ]]
    }
  }]
};

document.querySelector<HTMLDivElement>("#app")!.innerHTML = `
  <div class="shell">
    <header class="topbar">
      <a class="brand" href="#" aria-label="EarthDetail inicio"><span class="brand-mark">E</span><span>EarthDetail</span><small>WEB / LOCAL</small></a>
      <div class="top-status"><span class="status-dot"></span> Procesamiento local · importación en segundo plano</div>
      <button id="save-button" class="button button-primary">Guardar proyecto</button>
    </header>
    <div class="workspace">
      <aside class="sidebar">
        <div class="eyebrow">ESPACIO DE TRABAJO</div>
        <h1>Azabal</h1>
        <p class="muted">Zona piloto · Extremadura</p>
        <section class="panel-section">
          <div class="section-heading"><h2>Capas</h2><span class="count" id="feature-count">1</span></div>
          <label class="layer-row">
            <input id="layer-toggle" type="checkbox" checked />
            <span class="layer-swatch"></span>
            <span><b id="layer-title">Ejemplo de edificios</b><small id="layer-subtitle">GeoJSON · sintético</small></span>
          </label>
        </section>
        <section class="panel-section">
          <div class="section-heading"><h2>Datos</h2></div>
          <button id="import-button" class="button button-secondary full">Importar GeoJSON</button>
          <input id="file-input" type="file" accept=".json,.geojson,application/geo+json,application/json" hidden />
          <p class="hint">Primera capa: GeoJSON principal. Segunda capa: datos para comparar. Límite por archivo: 100 MiB.</p>
          <button id="analyze-button" class="button button-secondary full">Analizar geometrías</button>
          <label class="hint" for="compare-file-input">Segunda capa para comparar</label>
          <input id="compare-file-input" type="file" accept=".json,.geojson,application/geo+json,application/json" />
          <button id="compare-button" class="button button-secondary full" disabled>Comparar capas</button>
          <div id="comparison-summary" class="comparison-summary hint">Carga una segunda capa para activar la comparación.</div>
          <button id="export-comparison-button" class="button button-secondary full" disabled>Exportar discrepancias GeoJSON</button>
          <button id="clear-comparison-button" class="button button-secondary full" disabled>Limpiar comparación</button>
        </section>
        <section class="panel-section">
          <div class="section-heading"><h2>Trabajos locales</h2><span class="count" id="job-count">0</span></div>
          <div id="job-list" class="job-list"><p class="hint">Todavía no hay trabajos.</p></div>
        </section>
        <section class="panel-section">
          <div class="section-heading"><h2>Procesamiento</h2><span class="pill">LOCAL</span></div>
          <div class="capability"><span>CPU / Web Workers</span><b id="worker-status">Comprobando…</b></div>
          <div class="capability"><span>WebAssembly</span><b id="wasm-status">Comprobando…</b></div>
          <div class="capability"><span>WebGPU (diagnóstico)</span><b id="gpu-status">Comprobando…</b></div>
          <div class="capability"><span>Almacenamiento</span><b id="storage-status">Comprobando…</b></div>
        </section>
        <div class="sidebar-footer">Prototipo local-first · Teselas base OSM de solo lectura</div>
      </aside>
      <main class="map-area">
        <div class="map-toolbar"><div><b>Visor geográfico</b><span> · EPSG:4326</span></div><div class="map-actions"><span class="source-tag">OpenStreetMap (teselas)</span></div></div>
        <div id="map" role="application" aria-label="Mapa de Azabal"></div>
        <div class="map-legend"><span class="legend-square"></span> <span id="legend-label">Entidad de demostración</span> <span id="legend-note" class="legend-note">Los datos son sintéticos, no cartografía real.</span></div>
      </main>
    </div>
    <div id="toast" class="toast" role="status" aria-live="polite"></div>
  </div>
`;

const map = L.map("map", { zoomControl: true, preferCanvas: true }).setView([40.29745, -6.30005], 17);
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 19,
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
}).addTo(map);

let currentData: GeoJSON.FeatureCollection = sample;
let currentSourceName = "Ejemplo de edificios";
let currentIsSynthetic = true;
let comparisonData: GeoJSON.FeatureCollection | null = null;
let comparisonSourceName = "Segunda capa";
let comparisonOverlay: L.LayerGroup | null = null;
let activeComparisonWorker: Worker | null = null;
let comparisonSequence = 0;
let latestComparison: FeatureComparison | null = null;
let latestComparisonSource: GeoJSON.FeatureCollection | null = null;
let latestComparisonTarget: GeoJSON.FeatureCollection | null = null;
let latestComparisonSourceName = currentSourceName;
let latestComparisonTargetName = comparisonSourceName;
let geoLayer: L.GeoJSON | null = null;

const toast = document.querySelector<HTMLDivElement>("#toast")!;
const count = document.querySelector<HTMLSpanElement>("#feature-count")!;
const layerTitle = document.querySelector<HTMLElement>("#layer-title")!;
const layerSubtitle = document.querySelector<HTMLElement>("#layer-subtitle")!;
const legendLabel = document.querySelector<HTMLSpanElement>("#legend-label")!;
const legendNote = document.querySelector<HTMLSpanElement>("#legend-note")!;
const jobList = document.querySelector<HTMLDivElement>("#job-list")!;
const jobCount = document.querySelector<HTMLSpanElement>("#job-count")!;
const compareButton = document.querySelector<HTMLButtonElement>("#compare-button")!;
const exportComparisonButton = document.querySelector<HTMLButtonElement>("#export-comparison-button")!;
const clearComparisonButton = document.querySelector<HTMLButtonElement>("#clear-comparison-button")!;
const comparisonSummary = document.querySelector<HTMLDivElement>("#comparison-summary")!;

function notify(message: string): void {
  if (toastTimer !== null) window.clearTimeout(toastTimer);
  toast.textContent = message;
  toast.classList.add("visible");
  toastTimer = window.setTimeout(() => {
    toast.classList.remove("visible");
    toastTimer = null;
  }, 3200);
}

function escapeHtml(value: string): string {
  return value.replace(/[&<>"']/g, char => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]!);
}

function featurePopup(feature: GeoJSON.Feature, fallback: string): string {
  const label = String(feature.properties?.label ?? feature.properties?.name ?? feature.properties?.class ?? feature.id ?? fallback);
  return `<strong>${escapeHtml(label)}</strong>`;
}

function updateLayerLabels(): void {
  layerTitle.textContent = currentSourceName;
  layerSubtitle.textContent = currentIsSynthetic ? "GeoJSON · sintético" : "GeoJSON · archivo local";
  legendLabel.textContent = currentIsSynthetic ? "Entidad de demostración" : currentSourceName;
  legendNote.textContent = currentIsSynthetic
    ? "Los datos son sintéticos, no cartografía real."
    : "Capa local cargada en el navegador · archivo original intacto.";
}

function renderLayer(): void {
  geoLayer?.remove();
  geoLayer = L.geoJSON(currentData, {
    style: { color: "#55d6a0", weight: 2, fillColor: "#55d6a0", fillOpacity: 0.25 },
    pointToLayer: (_feature, latlng) => L.circleMarker(latlng, {
      radius: 6, color: "#55d6a0", fillColor: "#55d6a0", fillOpacity: 0.8
    }),
    onEachFeature: (feature, layer) => {
      layer.bindPopup(featurePopup(feature, "Entidad"));
    }
  });
  if (document.querySelector<HTMLInputElement>("#layer-toggle")!.checked) geoLayer.addTo(map);
  count.textContent = String(currentData.features.length);
  updateLayerLabels();
}

function renderJobs(jobs: ProcessingJob[]): void {
  const ordered = [...jobs].sort((a, b) => b.updatedAt - a.updatedAt);
  jobCount.textContent = String(ordered.length);
  if (!ordered.length) {
    jobList.innerHTML = '<p class="hint">Todavía no hay trabajos.</p>';
    return;
  }
  jobList.innerHTML = ordered.slice(0, 6).map(job => {
    const title = job.kind === "geometry-analysis" ? "Análisis de geometrías" : job.kind;
    const safeTitle = escapeHtml(title);
    const safeStage = escapeHtml(job.stage);
    const status = escapeHtml(job.status);
    const safeProgress = Number.isFinite(job.progress)
      ? Math.max(0, Math.min(100, Math.round(job.progress)))
      : 0;
    const cancel = job.status === "running"
      ? `<button class="job-cancel" data-job-id="${escapeHtml(job.id)}">Cancelar</button>`
      : "";
    return `<div class="job-card"><div class="job-title"><b>${safeTitle}</b><span>${status}</span></div><div class="job-stage">${safeStage}</div><div class="job-progress"><span style="width:${safeProgress}%"></span></div><div class="job-meta"><span>${safeProgress}%</span>${cancel}</div></div>`;
  }).join("");
  jobList.querySelectorAll<HTMLButtonElement>(".job-cancel").forEach(button => {
    button.addEventListener("click", () => {
      const id = button.dataset.jobId;
      if (id) jobRunner.cancel(id);
    });
  });
}

async function refreshJobs(): Promise<void> {
  renderJobs(await listJobs());
}

async function analyzeCurrentLayer(): Promise<void> {
  const snapshot = currentData;
  const jobId = `geometry-${Date.now()}-${++jobSequence}`;
  type GeometryAnalysisResult = {
    featureCount: number;
    geometryTypes: Record<string, number>;
    metrics: { lengthMeters: number; areaSquareMeters: number; vertexCount: number };
  };
  const job = createJob<{ featureCount: number }, GeometryAnalysisResult>(
    jobId,
    "geometry-analysis",
    { featureCount: snapshot.features.length }
  );
  await saveJob(job);
  await refreshJobs();
  const result = await jobRunner.run<{ featureCount: number }, GeometryAnalysisResult>(job, async (_input, context) => {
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
          // Serialize IndexedDB progress writes so earlier updates cannot overtake completion.
          progressChain = progressChain.then(async () => {
            if (settled || context.signal.aborted) return;
            await context.reportProgress(message.progress, message.stage);
            await refreshJobs();
          }).catch(error => {
            cleanup();
            reject(error);
          });
        } else if (message.type === "completed") {
          progressChain.then(() => {
            if (settled) return;
            cleanup();
            resolve(message.result as GeometryAnalysisResult);
          }).catch(error => {
            cleanup();
            reject(error);
          });
        } else if (message.type === "cancelled") {
          cleanup();
          reject(new DOMException("Cancelled", "AbortError"));
        } else if (message.type === "failed") {
          cleanup();
          reject(new Error(message.error ?? "Falló el análisis geométrico."));
        }
      });
      worker.addEventListener("error", event => {
        cleanup();
        reject(new Error(event.message || "Falló el trabajador GIS."));
      });
      worker.postMessage({ type: "start", id: job.id, data: snapshot, chunkSize: 500 });
    });
  });
  await refreshJobs();
  if (result.status === "completed" && result.result) {
    const summary = Object.entries(result.result.geometryTypes).map(([type, value]) => `${type}: ${value}`).join(", ");
    const metrics = result.result.metrics;
    const area = (metrics.areaSquareMeters / 10000).toLocaleString("es-ES", { maximumFractionDigits: 2 });
    const length = metrics.lengthMeters.toLocaleString("es-ES", { maximumFractionDigits: 1 });
    notify(`Análisis: ${result.result.featureCount} entidades · ${area} ha · ${length} m (longitud/perímetro) · ${metrics.vertexCount} vértices. ${summary}`);
  } else if (result.status === "failed") {
    notify(result.error ?? "El análisis ha fallado.");
  } else if (result.status === "cancelled") {
    notify("Análisis cancelado.");
  }
}

function buildComparisonOverlayLayer(
  collection: GeoJSON.FeatureCollection,
  color: string,
  fillOpacity: number,
  labelPrefix: string
): L.GeoJSON {
  return L.geoJSON(collection, {
    style: { color, weight: 2, fillColor: color, fillOpacity },
    pointToLayer: (_feature, latlng) => L.circleMarker(latlng, {
      radius: 6, color, fillColor: color, fillOpacity: Math.min(1, fillOpacity + 0.4)
    }),
    onEachFeature: (feature, layer) => {
      layer.bindPopup(`${escapeHtml(labelPrefix)} · ${featurePopup(feature, "Entidad")}`);
    }
  });
}

function resetComparisonResult(): void {
  latestComparison = null;
  latestComparisonSource = null;
  latestComparisonTarget = null;
  exportComparisonButton.disabled = true;
}

async function runComparison(): Promise<void> {
  if (!comparisonData) {
    notify("Primero carga una segunda capa GeoJSON.");
    return;
  }
  activeComparisonWorker?.terminate();
  activeComparisonWorker = null;
  const sourceData = currentData;
  const targetData = comparisonData;
  const sourceName = currentSourceName;
  const targetName = comparisonSourceName;
  const id = ++comparisonSequence;
  const worker = new Worker(new URL("./comparison.worker.ts", import.meta.url), { type: "module" });
  activeComparisonWorker = worker;
  compareButton.disabled = true;
  compareButton.textContent = "Comparando…";
  resetComparisonResult();
  try {
    const result = await new Promise<FeatureComparison>((resolve, reject) => {
      const cleanup = () => {
        if (activeComparisonWorker === worker) activeComparisonWorker = null;
        worker.terminate();
      };
      worker.addEventListener("message", (event: MessageEvent) => {
        if (event.data.id !== id) return;
        cleanup();
        if (event.data.ok) resolve(event.data.result as FeatureComparison);
        else reject(new Error(event.data.error ?? "Falló la comparación espacial."));
      });
      worker.addEventListener("error", event => {
        cleanup();
        reject(new Error(event.message || "Falló el trabajador de comparación."));
      });
      worker.postMessage({ id, source: sourceData, target: targetData });
    });
    if (id !== comparisonSequence) return;
    comparisonOverlay?.remove();
    comparisonOverlay = L.layerGroup();
    const sourceOnlyData: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: result.sourceOnly.map(index => sourceData.features[index]).filter(Boolean)
    };
    const targetOnlyData: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: result.targetOnly.map(index => targetData.features[index]).filter(Boolean)
    };
    const matchedData: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: result.matches.map(match => sourceData.features[match.sourceIndex]).filter(Boolean)
    };
    comparisonOverlay.addLayer(buildComparisonOverlayLayer(sourceOnlyData, "#f08a72", 0.3, "Solo capa principal"));
    comparisonOverlay.addLayer(buildComparisonOverlayLayer(targetOnlyData, "#70a9ff", 0.3, "Solo segunda capa"));
    comparisonOverlay.addLayer(buildComparisonOverlayLayer(matchedData, "#55d6a0", 0.12, "Coincidencia"));
    comparisonOverlay.addTo(map);

    latestComparison = result;
    latestComparisonSource = sourceData;
    latestComparisonTarget = targetData;
    latestComparisonSourceName = sourceName;
    latestComparisonTargetName = targetName;

    const discrepancyCount = result.sourceOnly.length + result.targetOnly.length + result.ambiguousSource.length;
    comparisonSummary.textContent = `Coincidencias: ${result.matches.length} · Solo capa principal: ${result.sourceOnly.length} · Solo segunda capa: ${result.targetOnly.length} · Ambiguas: ${result.ambiguousSource.length}`;
    clearComparisonButton.disabled = false;
    exportComparisonButton.disabled = discrepancyCount === 0;
    notify("Comparación terminada. Las discrepancias están resaltadas en el mapa.");
  } catch (error) {
    if (id === comparisonSequence) {
      notify(error instanceof Error ? error.message : "No se pudo comparar las capas.");
    }
  } finally {
    if (id === comparisonSequence) {
      compareButton.disabled = !comparisonData;
      compareButton.textContent = "Comparar capas";
    }
  }
}

function exportComparison(): void {
  if (!latestComparison || !latestComparisonSource || !latestComparisonTarget) {
    notify("No hay resultados de comparación disponibles para exportar.");
    return;
  }
  const collection = buildDiscrepancyCollection(
    latestComparisonSource,
    latestComparisonTarget,
    latestComparison,
    {
      sourceName: latestComparisonSourceName,
      targetName: latestComparisonTargetName
    }
  );
  if (!collection.features.length) {
    notify("No se encontraron discrepancias para exportar.");
    return;
  }
  const blob = new Blob([JSON.stringify(collection, null, 2) + "\n"], { type: "application/geo+json;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  const stamp = new Date().toISOString().replace(/[:.]/g, "-");
  anchor.href = url;
  anchor.download = `earthdetail-discrepancies-${stamp}.geojson`;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  notify(`Exportadas ${collection.features.length} discrepancias en formato GeoJSON.`);
}

function clearComparison(): void {
  comparisonSequence++;
  activeComparisonWorker?.terminate();
  activeComparisonWorker = null;
  comparisonOverlay?.remove();
  comparisonOverlay = null;
  resetComparisonResult();
  compareButton.disabled = !comparisonData;
  compareButton.textContent = "Comparar capas";
  comparisonSummary.textContent = "Comparación eliminada.";
  clearComparisonButton.disabled = true;
}

document.querySelector<HTMLInputElement>("#layer-toggle")!.addEventListener("change", renderLayer);
document.querySelector<HTMLButtonElement>("#analyze-button")!.addEventListener("click", () => {
  void analyzeCurrentLayer().catch(error => notify(error instanceof Error ? error.message : "No se pudo iniciar el análisis."));
});

document.querySelector<HTMLInputElement>("#compare-file-input")!.addEventListener("change", async event => {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;
  const requestId = ++latestCompareImportId;
  try {
    notify("Validando segunda capa…");
    const imported = await importGeoJSON(file);
    if (requestId !== latestCompareImportId) return;
    comparisonData = imported;
    comparisonSourceName = file.name;
    compareButton.disabled = false;
    comparisonSummary.textContent = `Segunda capa cargada (${file.name}): ${comparisonData.features.length} entidades.`;
    notify(`Segunda capa cargada: ${comparisonData.features.length} entidades.`);
  } catch (error) {
    if (requestId !== latestCompareImportId) return;
    comparisonData = null;
    compareButton.disabled = true;
    notify(error instanceof Error ? error.message : "No se pudo importar la segunda capa.");
  } finally {
    input.value = "";
  }
});

compareButton.addEventListener("click", () => { void runComparison(); });
clearComparisonButton.addEventListener("click", clearComparison);
exportComparisonButton.addEventListener("click", exportComparison);

document.querySelector<HTMLButtonElement>("#import-button")!.addEventListener("click", () => {
  document.querySelector<HTMLInputElement>("#file-input")!.click();
});

document.querySelector<HTMLInputElement>("#file-input")!.addEventListener("change", async event => {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;
  const requestId = ++latestPrimaryImportId;
  try {
    notify("Validando GeoJSON en segundo plano…");
    const imported = await importGeoJSON(file);
    if (requestId !== latestPrimaryImportId) return;
    currentData = imported;
    currentSourceName = file.name;
    currentIsSynthetic = false;
    renderLayer();
    const bounds = geoLayer?.getBounds();
    if (bounds && bounds.isValid()) map.fitBounds(bounds.pad(0.15));
    notify(`Cargadas ${currentData.features.length} entidades desde ${file.name}.`);
  } catch (error) {
    if (requestId !== latestPrimaryImportId) return;
    notify(error instanceof Error ? error.message : "No se pudo importar el archivo.");
  } finally {
    input.value = "";
  }
});

document.querySelector<HTMLButtonElement>("#save-button")!.addEventListener("click", async () => {
  const project: StoredProject = {
    id: PROJECT_ID,
    name: currentIsSynthetic ? "Azabal" : currentSourceName,
    updatedAt: Date.now(),
    geojson: currentData
  };
  try {
    await saveProject(project);
    notify("Proyecto guardado en el almacenamiento local del navegador.");
  } catch (error) {
    notify(error instanceof Error ? error.message : "No se pudo guardar el proyecto.");
  }
});

async function detectHardwareCapabilities(): Promise<void> {
  const workerStatus = document.querySelector<HTMLElement>("#worker-status")!;
  const hasWorkers = typeof Worker !== "undefined";
  const cores = typeof navigator.hardwareConcurrency === "number" && navigator.hardwareConcurrency > 0
    ? `${navigator.hardwareConcurrency} hilos`
    : "Disponible";
  workerStatus.textContent = hasWorkers ? cores : "No disponible";
  workerStatus.className = hasWorkers ? "available" : "unavailable";

  const wasmStatus = document.querySelector<HTMLElement>("#wasm-status")!;
  const hasWasm = typeof WebAssembly === "object";
  wasmStatus.textContent = hasWasm ? "Soportado (sin módulos activos)" : "No disponible";
  wasmStatus.className = hasWasm ? "available" : "unavailable";

  const storageStatus = document.querySelector<HTMLElement>("#storage-status")!;
  const hasIdb = typeof indexedDB !== "undefined";
  storageStatus.textContent = hasIdb ? "IndexedDB" : "No disponible";
  storageStatus.className = hasIdb ? "available" : "unavailable";

  const gpuStatus = document.querySelector<HTMLElement>("#gpu-status")!;
  const gpu = (navigator as Navigator & { gpu?: { requestAdapter?: () => Promise<unknown | null> } }).gpu;
  if (!gpu || typeof gpu.requestAdapter !== "function") {
    gpuStatus.textContent = "No disponible";
    gpuStatus.className = "unavailable";
    return;
  }
  try {
    const adapter = await gpu.requestAdapter();
    gpuStatus.textContent = adapter ? "Adaptador listo (sin cargas GPU aún)" : "Sin adaptador";
    gpuStatus.className = adapter ? "available" : "unavailable";
  } catch {
    gpuStatus.textContent = "No disponible";
    gpuStatus.className = "unavailable";
  }
}

renderLayer();
void detectHardwareCapabilities();

void recoverInterruptedJobs()
  .then(renderJobs)
  .catch(() => undefined);

void loadProject(PROJECT_ID).then(project => {
  if (project) {
    currentData = project.geojson;
    currentSourceName = project.name || "Proyecto local";
    currentIsSynthetic = project.name === "Azabal" &&
      project.geojson.features.length === 1 &&
      project.geojson.features[0]?.id === "synthetic-1";
    renderLayer();
    notify("Proyecto local de Azabal recuperado.");
  }
}).catch(() => notify("El almacenamiento local no está disponible en este contexto."));
