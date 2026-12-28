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
const geojsonWorker = new Worker(new URL("./geojson.worker.ts", import.meta.url), { type: "module" });
let importSequence = 0;
const pendingImports = new Map<number, { resolve: (data: GeoJSON.FeatureCollection) => void; reject: (error: Error) => void }>();
geojsonWorker.addEventListener("message", (event: MessageEvent<{ id: number; ok: boolean; data?: GeoJSON.FeatureCollection; error?: string }>) => {
  const pending = pendingImports.get(event.data.id);
  if (!pending) return;
  pendingImports.delete(event.data.id);
  if (event.data.ok && event.data.data) pending.resolve(event.data.data);
  else pending.reject(new Error(event.data.error ?? "No se pudo importar el GeoJSON."));
});
geojsonWorker.addEventListener("error", () => {
  for (const pending of pendingImports.values()) pending.reject(new Error("El trabajador de importación ha fallado."));
  pendingImports.clear();
});
function importGeoJSON(file: File): Promise<GeoJSON.FeatureCollection> {
  if (file.size > MAX_GEOJSON_BYTES) return Promise.reject(new Error("El archivo supera el límite inicial de 100 MiB."));
  const id = ++importSequence;
  return new Promise((resolve, reject) => {
    pendingImports.set(id, { resolve, reject });
    geojsonWorker.postMessage({ id, file });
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
          <label class="layer-row"><input id="layer-toggle" type="checkbox" checked /><span class="layer-swatch"></span><span><b>Ejemplo de edificios</b><small>GeoJSON · sintético</small></span></label>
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
          <div class="capability"><span>CPU / JavaScript</span><b class="available">Disponible</b></div>
          <div class="capability"><span>WebAssembly</span><b class="available">Disponible</b></div>
          <div class="capability"><span>WebGPU</span><b id="gpu-status">Comprobando…</b></div>
          <div class="capability"><span>Almacenamiento</span><b class="available">IndexedDB</b></div>
        </section>
        <div class="sidebar-footer">Prototipo inicial · Sin conexión a OSM todavía</div>
      </aside>
      <main class="map-area">
        <div class="map-toolbar"><div><b>Visor geográfico</b><span> · EPSG:4326</span></div><div class="map-actions"><span class="source-tag">OpenStreetMap</span></div></div>
        <div id="map" role="application" aria-label="Mapa de Azabal"></div>
        <div class="map-legend"><span class="legend-square"></span> Entidad de demostración <span class="legend-note">Los datos son sintéticos, no cartografía real.</span></div>
      </main>
    </div>
    <div id="toast" class="toast" role="status" aria-live="polite"></div>
  </div>
`;

const map = L.map("map", { zoomControl: true }).setView([40.29745, -6.30005], 17);
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 19,
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
}).addTo(map);

let currentData = sample;
let comparisonData: GeoJSON.FeatureCollection | null = null;
let comparisonOverlay: L.LayerGroup | null = null;
let comparisonSequence = 0;
let latestComparison: FeatureComparison | null = null;\nlet latestComparisonSource: GeoJSON.FeatureCollection | null = null;\nlet latestComparisonTarget: GeoJSON.FeatureCollection | null = null;
let geoLayer = L.geoJSON(sample, { style: { color: "#55d6a0", weight: 2, fillColor: "#55d6a0", fillOpacity: 0.25 } }).addTo(map);
const toast = document.querySelector<HTMLDivElement>("#toast")!;
const count = document.querySelector<HTMLSpanElement>("#feature-count")!;
const jobList = document.querySelector<HTMLDivElement>("#job-list")!;
const jobCount = document.querySelector<HTMLSpanElement>("#job-count")!;

function notify(message: string): void {
  toast.textContent = message;
  toast.classList.add("visible");
  window.setTimeout(() => toast.classList.remove("visible"), 2800);
}

function renderLayer(): void {
  geoLayer.remove();
  geoLayer = L.geoJSON(currentData, {
    style: { color: "#55d6a0", weight: 2, fillColor: "#55d6a0", fillOpacity: 0.25 },
    pointToLayer: (_feature, latlng) => L.circleMarker(latlng, {
      radius: 6, color: "#55d6a0", fillColor: "#55d6a0", fillOpacity: 0.8
    }),
    onEachFeature: (feature, layer) => {
      const label = String(feature.properties?.label ?? feature.properties?.class ?? "Entidad");
      layer.bindPopup(`<strong>${escapeHtml(label)}</strong>`);
    }
  });
  if (document.querySelector<HTMLInputElement>("#layer-toggle")!.checked) geoLayer.addTo(map);
  count.textContent = String(currentData.features.length);
}


function renderJobs(jobs: ProcessingJob[]): void {
  jobs.sort((a, b) => b.updatedAt - a.updatedAt);
  jobCount.textContent = String(jobs.length);
  if (!jobs.length) {
    jobList.innerHTML = '<p class="hint">Todavía no hay trabajos.</p>';
    return;
  }
  jobList.innerHTML = jobs.slice(0, 6).map(job => {
    const title = job.kind === "geometry-analysis" ? "Análisis de geometrías" : job.kind;
    const safeTitle = escapeHtml(title);
    const safeStage = escapeHtml(job.stage);
    const status = escapeHtml(job.status);
    const cancel = job.status === "running" ? `<button class="job-cancel" data-job-id="${escapeHtml(job.id)}">Cancelar</button>` : "";
    return `<div class="job-card"><div class="job-title"><b>${safeTitle}</b><span>${status}</span></div><div class="job-stage">${safeStage}</div><div class="job-progress"><span style="width:${Math.max(0, Math.min(100, job.progress))}%"></span></div><div class="job-meta"><span>${job.progress}%</span>${cancel}</div></div>`;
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
  const job = createJob<{ featureCount: number }, { featureCount: number; geometryTypes: Record<string, number>; metrics: { lengthMeters: number; areaSquareMeters: number; vertexCount: number } }>(`geometry-${Date.now()}`, "geometry-analysis", { featureCount: snapshot.features.length });
  await saveJob(job);
  await refreshJobs();
  const result = await jobRunner.run<{ featureCount: number }, { featureCount: number; geometryTypes: Record<string, number>; metrics: { lengthMeters: number; areaSquareMeters: number; vertexCount: number } }>(job, async (_input, context) => {
    const worker = new Worker(new URL("./geometry.worker.ts", import.meta.url), { type: "module" });
    const workerResult = await new Promise<{ featureCount: number; geometryTypes: Record<string, number>; metrics: { lengthMeters: number; areaSquareMeters: number; vertexCount: number } }>((resolve, reject) => {
      let settled = false;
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
      worker.addEventListener("message", async (event: MessageEvent) => {
        const message = event.data;
        if (message.id !== job.id || settled) return;
        if (message.type === "progress") {
          try {
            await context.reportProgress(message.progress, message.stage);
            await refreshJobs();
          } catch (error) {
            cleanup();
            reject(error);
          }
        } else if (message.type === "completed") {
          cleanup();
          resolve(message.result);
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
    return workerResult;
  });
  await refreshJobs();
  if (result.status === "completed" && result.result) {
    const summary = Object.entries(result.result.geometryTypes).map(([type, value]) => `${type}: ${value}`).join(", ");
    const metrics = result.result.metrics;
    const area = (metrics.areaSquareMeters / 10000).toLocaleString("es-ES", { maximumFractionDigits: 2 });
    const length = metrics.lengthMeters.toLocaleString("es-ES", { maximumFractionDigits: 1 });
    notify(`Análisis: ${result.result.featureCount} entidades · ${area} ha · ${length} m lineales · ${metrics.vertexCount} vértices. ${summary}`);
  } else if (result.status === "failed") notify(result.error ?? "El análisis ha fallado.");
  else if (result.status === "cancelled") notify("Análisis cancelado.");
}
async function runComparison(): Promise<void> {
  if (!comparisonData) {
    notify("Primero carga una segunda capa GeoJSON.");
    return;
  }
  const sourceData = currentData;
  const targetData = comparisonData;
  const id = ++comparisonSequence;
  const worker = new Worker(new URL("./comparison.worker.ts", import.meta.url), { type: "module" });
  const button = document.querySelector<HTMLButtonElement>("#compare-button")!;
  button.disabled = true;
  button.textContent = "Comparando…";
  try {
    const result = await new Promise<FeatureComparison>((resolve, reject) => {
      const cleanup = () => worker.terminate();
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
    comparisonOverlay?.remove();
    comparisonOverlay = L.layerGroup();
    const sourceOnlyData: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: result.sourceOnly.map(index => sourceData.features[index])
    };
    const targetOnlyData: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: result.targetOnly.map(index => targetData.features[index])
    };
    const matchedData: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: result.matches.map(match => sourceData.features[match.sourceIndex])
    };
    const sourceOnly = L.geoJSON(sourceOnlyData, { style: { color: "#f08a72", weight: 2, fillColor: "#f08a72", fillOpacity: 0.3 } });
    const targetOnly = L.geoJSON(targetOnlyData, { style: { color: "#70a9ff", weight: 2, fillColor: "#70a9ff", fillOpacity: 0.3 } });
    const matched = L.geoJSON(matchedData, { style: { color: "#55d6a0", weight: 2, fillColor: "#55d6a0", fillOpacity: 0.12 } });
    comparisonOverlay.addLayer(sourceOnly);
    comparisonOverlay.addLayer(targetOnly);
    comparisonOverlay.addLayer(matched);
    comparisonOverlay.addTo(map);
    const summary = document.querySelector<HTMLDivElement>("#comparison-summary")!;
    summary.textContent = `Coincidencias: ${result.matches.length} · Solo capa principal: ${result.sourceOnly.length} · Solo segunda capa: ${result.targetOnly.length} · Ambiguas: ${result.ambiguousSource.length}`;
    document.querySelector<HTMLButtonElement>("#clear-comparison-button")!.disabled = false;
    notify("Comparación terminada. Las discrepancias están resaltadas en el mapa.");
  } catch (error) {
    notify(error instanceof Error ? error.message : "No se pudo comparar las capas.");
  } finally {
    button.disabled = !comparisonData;
    button.textContent = "Comparar capas";
  }
}

function clearComparison(): void {
  comparisonOverlay?.remove();
  comparisonOverlay = null;
  document.querySelector<HTMLDivElement>("#comparison-summary")!.textContent = "Comparación eliminada.";
  document.querySelector<HTMLButtonElement>("#clear-comparison-button")!.disabled = true;
}

function escapeHtml(value: string): string {
  return value.replace(/[&<>"']/g, char => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]!);
}

document.querySelector<HTMLInputElement>("#layer-toggle")!.addEventListener("change", renderLayer);
document.querySelector<HTMLButtonElement>("#analyze-button")!.addEventListener("click", () => { void analyzeCurrentLayer().catch(error => notify(error instanceof Error ? error.message : "No se pudo iniciar el análisis.")); });
document.querySelector<HTMLInputElement>("#compare-file-input")!.addEventListener("change", async event => {
  const file = (event.target as HTMLInputElement).files?.[0];
  if (!file) return;
  try {
    notify("Validando segunda capa…");
    comparisonData = await importGeoJSON(file);
    document.querySelector<HTMLButtonElement>("#compare-button")!.disabled = false;
    document.querySelector<HTMLDivElement>("#comparison-summary")!.textContent = `Segunda capa cargada: ${comparisonData.features.length} entidades.`;
    notify(`Segunda capa cargada: ${comparisonData.features.length} entidades.`);
  } catch (error) {
    comparisonData = null;
    document.querySelector<HTMLButtonElement>("#compare-button")!.disabled = true;
    notify(error instanceof Error ? error.message : "No se pudo importar la segunda capa.");
  } finally {
    (event.target as HTMLInputElement).value = "";
  }
});
document.querySelector<HTMLButtonElement>("#compare-button")!.addEventListener("click", () => { void runComparison(); });
document.querySelector<HTMLButtonElement>("#clear-comparison-button")!.addEventListener("click", clearComparison);\ndocument.querySelector<HTMLButtonElement>("#export-comparison-button")!.addEventListener("click", exportComparison);

document.querySelector<HTMLButtonElement>("#import-button")!.addEventListener("click", () => {
  document.querySelector<HTMLInputElement>("#file-input")!.click();
});

document.querySelector<HTMLInputElement>("#file-input")!.addEventListener("change", async event => {
  const file = (event.target as HTMLInputElement).files?.[0];
  if (!file) return;
  try {
    notify("Validando GeoJSON en segundo plano…");
    currentData = await importGeoJSON(file);
    renderLayer();
    const bounds = geoLayer.getBounds();
    if (bounds.isValid()) map.fitBounds(bounds.pad(0.15));
    notify(`Cargadas ${currentData.features.length} entidades desde ${file.name}.`);
  } catch (error) {
    notify(error instanceof Error ? error.message : "No se pudo importar el archivo.");
  } finally {
    (event.target as HTMLInputElement).value = "";
  }
});

document.querySelector<HTMLButtonElement>("#save-button")!.addEventListener("click", async () => {
  const project: StoredProject = {
    id: PROJECT_ID,
    name: "Azabal",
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

void recoverInterruptedJobs().then(renderJobs).catch(() => undefined);
void refreshJobs().catch(() => undefined);

void loadProject(PROJECT_ID).then(project => {
  if (project) {
    currentData = project.geojson;
    renderLayer();
    notify("Proyecto local de Azabal recuperado.");
  }
}).catch(() => notify("El almacenamiento local no está disponible en este contexto."));

const gpuStatus = document.querySelector<HTMLSpanElement>("#gpu-status")!;
gpuStatus.textContent = "gpu" in navigator ? "Disponible" : "No disponible";
gpuStatus.className = "gpu" in navigator ? "available" : "unavailable";
