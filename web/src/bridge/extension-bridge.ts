import { buildAcceptedCandidatesExport } from "../core/review-queue";
import type { ReviewCandidate } from "../core/types";

export const BRIDGE_CHANNEL = "earthdetail-extension-bridge";
export const BRIDGE_PROTOCOL_VERSION = "1.0.0";

export interface ExtensionProposalTransferMessage {
  channel: typeof BRIDGE_CHANNEL;
  version: typeof BRIDGE_PROTOCOL_VERSION;
  type: "TRANSFER_APPROVED_PROPOSALS";
  payload: {
    projectId: string;
    zoneId: string;
    exportedAt: string;
    approvedCount: number;
    featureCollection: GeoJSON.FeatureCollection;
    autoUploadAllowed: false;
  };
}

export function buildExtensionTransferMessage(
  projectId: string,
  zoneId: string,
  candidates: ReviewCandidate[],
  now = new Date().toISOString()
): ExtensionProposalTransferMessage {
  const featureCollection = buildAcceptedCandidatesExport(candidates);
  return {
    channel: BRIDGE_CHANNEL,
    version: BRIDGE_PROTOCOL_VERSION,
    type: "TRANSFER_APPROVED_PROPOSALS",
    payload: {
      projectId,
      zoneId,
      exportedAt: now,
      approvedCount: featureCollection.features.length,
      featureCollection,
      autoUploadAllowed: false
    }
  };
}

export function isValidBridgeMessage(value: unknown): value is ExtensionProposalTransferMessage {
  if (!value || typeof value !== "object") return false;
  const candidate = value as Partial<ExtensionProposalTransferMessage>;
  if (candidate.channel !== BRIDGE_CHANNEL) return false;
  if (candidate.version !== BRIDGE_PROTOCOL_VERSION) return false;
  if (candidate.type !== "TRANSFER_APPROVED_PROPOSALS") return false;
  const payload = candidate.payload;
  if (!payload || typeof payload !== "object") return false;
  if (payload.autoUploadAllowed !== false) return false;
  if (typeof payload.projectId !== "string" || typeof payload.zoneId !== "string") return false;
  if (!payload.featureCollection || payload.featureCollection.type !== "FeatureCollection") return false;
  return Array.isArray(payload.featureCollection.features);
}

/**
 * Sends explicitly approved review proposals over the same-origin window bridge
 * where the EarthDetail Manifest V3 extension content script can pick them up.
 */
export function dispatchApprovedProposalsToExtension(
  projectId: string,
  zoneId: string,
  candidates: ReviewCandidate[]
): ExtensionProposalTransferMessage {
  const message = buildExtensionTransferMessage(projectId, zoneId, candidates);
  if (typeof window !== "undefined" && typeof window.postMessage === "function") {
    window.postMessage(message, window.location.origin);
  }
  return message;
}
