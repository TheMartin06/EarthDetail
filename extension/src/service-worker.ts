import { isAllowedEarthDetailOrigin, isValidTransferMessage, STORAGE_BATCH_KEY } from "./protocol";
import type { ChromeGlobalLike, RuntimeRequest, RuntimeResponse, StoredProposalBatch } from "./types";

declare const chrome: ChromeGlobalLike;

export async function handleRuntimeRequest(
  request: RuntimeRequest,
  storage: ChromeGlobalLike["storage"]["local"],
  now = () => new Date().toISOString()
): Promise<RuntimeResponse> {
  if (!request || typeof request !== "object") {
    return { ok: false, error: "Mensaje de runtime inválido." };
  }

  switch (request.kind) {
    case "STORE_PROPOSAL_BATCH": {
      if (!isAllowedEarthDetailOrigin(request.origin)) {
        return { ok: false, error: "Origen no autorizado para transferir propuestas." };
      }
      if (!isValidTransferMessage(request.message)) {
        return { ok: false, error: "Lote rechazado: formato inválido o contiene propuestas no aprobadas." };
      }
      const { payload } = request.message;
      const batch: StoredProposalBatch = {
        projectId: payload.projectId,
        zoneId: payload.zoneId,
        exportedAt: payload.exportedAt,
        receivedAt: now(),
        origin: request.origin,
        approvedCount: payload.approvedCount,
        autoUploadAllowed: false,
        featureCollection: payload.featureCollection,
        inspectedIds: []
      };
      await storage.set({ [STORAGE_BATCH_KEY]: batch });
      return { ok: true, batch };
    }

    case "GET_PROPOSAL_BATCH": {
      const data = await storage.get(STORAGE_BATCH_KEY);
      const batch = (data[STORAGE_BATCH_KEY] as StoredProposalBatch | undefined) ?? null;
      return { ok: true, batch };
    }

    case "CLEAR_PROPOSAL_BATCH": {
      await storage.remove(STORAGE_BATCH_KEY);
      return { ok: true, batch: null };
    }

    case "TOGGLE_INSPECTED": {
      if (typeof request.proposalId !== "string" || !request.proposalId.trim()) {
        return { ok: false, error: "Identificador de propuesta inválido." };
      }
      const data = await storage.get(STORAGE_BATCH_KEY);
      const batch = (data[STORAGE_BATCH_KEY] as StoredProposalBatch | undefined) ?? null;
      if (!batch) return { ok: false, error: "No hay ningún lote almacenado." };
      const set = new Set(batch.inspectedIds);
      if (set.has(request.proposalId)) set.delete(request.proposalId);
      else set.add(request.proposalId);
      const updated: StoredProposalBatch = { ...batch, inspectedIds: [...set] };
      await storage.set({ [STORAGE_BATCH_KEY]: updated });
      return { ok: true, batch: updated };
    }

    default:
      return { ok: false, error: "Acción desconocida." };
  }
}

if (typeof chrome !== "undefined" && chrome.runtime?.onMessage) {
  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    const req = message as RuntimeRequest;
    if (req?.kind === "STORE_PROPOSAL_BATCH") {
      // Defense-in-depth: prefer Chrome's verified sender.origin over self-reported origin
      const verifiedOrigin = sender.origin ?? req.origin;
      handleRuntimeRequest({ ...req, origin: verifiedOrigin }, chrome.storage.local)
        .then(sendResponse)
        .catch(err => sendResponse({ ok: false, error: err instanceof Error ? err.message : "Error interno" }));
      return true;
    }
    handleRuntimeRequest(req, chrome.storage.local)
      .then(sendResponse)
      .catch(err => sendResponse({ ok: false, error: err instanceof Error ? err.message : "Error interno" }));
    return true;
  });
}
