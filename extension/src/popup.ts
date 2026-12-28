import type { ChromeGlobalLike, RuntimeResponse, StoredProposalBatch } from "./types";

declare const chrome: ChromeGlobalLike;

function sendRuntimeMessage(message: unknown): Promise<RuntimeResponse> {
  return new Promise(resolve => {
    chrome.runtime.sendMessage(message, response => {
      resolve(response ?? { ok: false, error: "Sin respuesta del service worker." });
    });
  });
}

function renderStatus(batch: StoredProposalBatch | null): void {
  const statusEl = document.getElementById("batch-status");
  if (!statusEl) return;
  statusEl.replaceChildren();

  if (!batch) {
    const empty = document.createElement("div");
    empty.className = "muted";
    empty.textContent = "Sin propuestas recibidas todavía. Envía propuestas aceptadas desde EarthDetail Web (pestaña Revisión).";
    statusEl.appendChild(empty);
    return;
  }

  const lines = [
    `Proyecto: ${batch.projectId}`,
    `Zona: ${batch.zoneId}`,
    `Propuestas aprobadas: ${batch.approvedCount}`,
    `Revisadas en editor: ${batch.inspectedIds.length}`,
    `Recibido: ${batch.receivedAt}`
  ];
  for (const line of lines) {
    const row = document.createElement("div");
    row.textContent = line;
    statusEl.appendChild(row);
  }
}

async function init(): Promise<void> {
  const resp = await sendRuntimeMessage({ kind: "GET_PROPOSAL_BATCH" });
  renderStatus(resp.ok ? (resp.batch ?? null) : null);

  const clearBtn = document.getElementById("clear-batch-btn");
  clearBtn?.addEventListener("click", async () => {
    await sendRuntimeMessage({ kind: "CLEAR_PROPOSAL_BATCH" });
    renderStatus(null);
  });
}

void init();
