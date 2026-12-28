import { osmIdAdapter } from "./adapters/osm-id-adapter";
import { detectEditorHost, rapidAdapter } from "./adapters/rapid-adapter";
import { summarizeProposalFeature } from "./protocol";
import type { ChromeGlobalLike, ProposalSummary, RuntimeResponse, StoredProposalBatch } from "./types";

declare const chrome: ChromeGlobalLike;

const HOST_ELEMENT_ID = "earthdetail-review-overlay-root";
const ADAPTERS = [osmIdAdapter, rapidAdapter];

function sendRuntimeMessage(message: unknown): Promise<RuntimeResponse> {
  return new Promise(resolve => {
    chrome.runtime.sendMessage(message, response => {
      resolve(response ?? { ok: false, error: "Sin respuesta del service worker." });
    });
  });
}

function buildPanelStyles(): string {
  return `
    :host {
      all: initial;
      position: fixed;
      right: 16px;
      bottom: 16px;
      z-index: 2147483000;
      font-family: system-ui, -apple-system, sans-serif;
    }
    .panel {
      width: 340px;
      max-height: 70vh;
      display: flex;
      flex-direction: column;
      background: #0d1117;
      color: #e6edf3;
      border: 1px solid #30363d;
      border-radius: 10px;
      box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45);
      overflow: hidden;
      font-size: 12.5px;
      line-height: 1.4;
    }
    .header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 10px 12px;
      background: #161b22;
      border-bottom: 1px solid #30363d;
      gap: 8px;
    }
    .title {
      font-weight: 600;
      color: #58a6ff;
      font-size: 13px;
    }
    .banner {
      padding: 6px 12px;
      background: #1f2937;
      color: #9be9a8;
      font-size: 11px;
      border-bottom: 1px solid #30363d;
    }
    .meta {
      padding: 8px 12px;
      color: #8b949e;
      font-size: 11.5px;
      border-bottom: 1px solid #21262d;
    }
    .list {
      overflow-y: auto;
      padding: 8px 10px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .item {
      background: #161b22;
      border: 1px solid #30363d;
      border-radius: 8px;
      padding: 8px 10px;
    }
    .item.inspected {
      opacity: 0.65;
      border-color: #238636;
    }
    .item-title {
      font-weight: 600;
      color: #e6edf3;
      margin-bottom: 3px;
    }
    .item-detail {
      color: #8b949e;
      font-size: 11.5px;
      margin-bottom: 6px;
    }
    .row {
      display: flex;
      gap: 6px;
      flex-wrap: wrap;
    }
    button {
      background: #21262d;
      color: #e6edf3;
      border: 1px solid #30363d;
      border-radius: 6px;
      padding: 4px 8px;
      font: inherit;
      font-size: 11.5px;
      cursor: pointer;
    }
    button:hover {
      background: #30363d;
    }
    .primary {
      background: #1f6feb;
      border-color: #388bfd;
    }
    .primary:hover {
      background: #388bfd;
    }
    .collapsed-btn {
      background: #0d1117;
      color: #58a6ff;
      border: 1px solid #388bfd;
      border-radius: 999px;
      padding: 8px 14px;
      font-weight: 600;
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
    }
  `;
}

function mountEditorPanel(): void {
  const adapter = detectEditorHost(window.location.href, ADAPTERS);
  if (!adapter) return;
  if (document.getElementById(HOST_ELEMENT_ID)) return;

  const host = document.createElement("div");
  host.id = HOST_ELEMENT_ID;
  document.documentElement.appendChild(host);

  const shadow = host.attachShadow({ mode: "open" });
  const styleEl = document.createElement("style");
  styleEl.textContent = buildPanelStyles();
  shadow.appendChild(styleEl);

  const container = document.createElement("div");
  shadow.appendChild(container);

  let collapsed = false;
  let currentBatch: StoredProposalBatch | null = null;

  const render = (): void => {
    container.replaceChildren();

    if (collapsed) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "collapsed-btn";
      const count = currentBatch?.approvedCount ?? 0;
      btn.textContent = `EarthDetail (${count})`;
      btn.addEventListener("click", () => {
        collapsed = false;
        render();
      });
      container.appendChild(btn);
      return;
    }

    const panel = document.createElement("section");
    panel.className = "panel";

    const header = document.createElement("div");
    header.className = "header";
    const title = document.createElement("span");
    title.className = "title";
    title.textContent = `EarthDetail · ${adapter.displayName}`;
    header.appendChild(title);

    const headerActions = document.createElement("div");
    headerActions.className = "row";
    const refreshBtn = document.createElement("button");
    refreshBtn.type = "button";
    refreshBtn.textContent = "Actualizar";
    refreshBtn.addEventListener("click", () => {
      void loadBatch();
    });
    const collapseBtn = document.createElement("button");
    collapseBtn.type = "button";
    collapseBtn.textContent = "Ocultar";
    collapseBtn.addEventListener("click", () => {
      collapsed = true;
      render();
    });
    headerActions.append(refreshBtn, collapseBtn);
    header.appendChild(headerActions);
    panel.appendChild(header);

    const banner = document.createElement("div");
    banner.className = "banner";
    banner.textContent = "Solo lectura · Revisión humana obligatoria · Sin subida automática a OSM";
    panel.appendChild(banner);

    const meta = document.createElement("div");
    meta.className = "meta";
    if (!currentBatch || currentBatch.approvedCount === 0) {
      meta.textContent = "No hay propuestas aprobadas recibidas desde EarthDetail Web.";
      panel.appendChild(meta);
      container.appendChild(panel);
      return;
    }

    const inspectedSet = new Set(currentBatch.inspectedIds);
    meta.textContent = `Zona: ${currentBatch.zoneId} · Aprobadas: ${currentBatch.approvedCount} · Revisadas aquí: ${inspectedSet.size}`;
    panel.appendChild(meta);

    const list = document.createElement("div");
    list.className = "list";

    const summaries: ProposalSummary[] = currentBatch.featureCollection.features.map((f, idx) =>
      summarizeProposalFeature(f, idx)
    );

    for (const item of summaries) {
      const card = document.createElement("article");
      card.className = inspectedSet.has(item.id) ? "item inspected" : "item";

      const itemTitle = document.createElement("div");
      itemTitle.className = "item-title";
      itemTitle.textContent = `${item.title} [${item.category}]`;

      const detail = document.createElement("div");
      detail.className = "item-detail";
      detail.textContent = `Fuente: ${item.source} · Licencia: ${item.license} · Confianza: ${item.confidence}`;

      const row = document.createElement("div");
      row.className = "row";

      if (item.centroid) {
        const [lon, lat] = item.centroid;
        const centerBtn = document.createElement("button");
        centerBtn.type = "button";
        centerBtn.className = "primary";
        centerBtn.textContent = "Centrar mapa";
        centerBtn.addEventListener("click", () => {
          const nextHash = adapter.buildCenterHash(new URL(window.location.href), lat, lon, 19);
          window.location.hash = nextHash;
        });
        row.appendChild(centerBtn);
      }

      const copyBtn = document.createElement("button");
      copyBtn.type = "button";
      copyBtn.textContent = "Copiar GeoJSON";
      copyBtn.addEventListener("click", () => {
        if (navigator.clipboard?.writeText) {
          void navigator.clipboard.writeText(JSON.stringify(item.feature, null, 2));
          copyBtn.textContent = "Copiado";
          window.setTimeout(() => {
            copyBtn.textContent = "Copiar GeoJSON";
          }, 1500);
        }
      });
      row.appendChild(copyBtn);

      const markBtn = document.createElement("button");
      markBtn.type = "button";
      markBtn.textContent = inspectedSet.has(item.id) ? "Reabrir" : "Marcar revisado";
      markBtn.addEventListener("click", async () => {
        const resp = await sendRuntimeMessage({ kind: "TOGGLE_INSPECTED", proposalId: item.id });
        if (resp.ok && resp.batch) {
          currentBatch = resp.batch;
          render();
        }
      });
      row.appendChild(markBtn);

      card.append(itemTitle, detail, row);
      list.appendChild(card);
    }

    panel.appendChild(list);
    container.appendChild(panel);
  };

  const loadBatch = async (): Promise<void> => {
    const resp = await sendRuntimeMessage({ kind: "GET_PROPOSAL_BATCH" });
    if (resp.ok) {
      currentBatch = resp.batch ?? null;
    }
    render();
  };

  void loadBatch();
}

mountEditorPanel();
