import { describe, expect, it } from "vitest";
import {
  BRIDGE_CHANNEL,
  BRIDGE_PROTOCOL_VERSION,
  isAllowedEarthDetailOrigin,
  isValidTransferMessage,
  summarizeProposalFeature
} from "../src/protocol";
import { handleRuntimeRequest } from "../src/service-worker";
import type { ChromeStorageAreaLike, ExtensionProposalTransferMessage, GeoJSONFeature } from "../src/types";

function makeApprovedFeature(overrides: Partial<GeoJSONFeature> = {}): GeoJSONFeature {
  return {
    type: "Feature",
    id: "cand-abc123",
    geometry: {
      type: "Polygon",
      coordinates: [[[-6.3001, 40.2974], [-6.3000, 40.2974], [-6.3000, 40.2975], [-6.3001, 40.2975], [-6.3001, 40.2974]]]
    },
    properties: {
      name: "Nave agrícola",
      building: "yes",
      _earthdetail: {
        candidate_id: "cand-abc123",
        project_id: "proj-1",
        zone_id: "valle-del-jerte",
        source: "Catastro INSPIRE",
        review_status: "accepted",
        reviewed_at: "2026-12-28T10:00:00.000Z",
        confidence: 0.87,
        provenance: {
          provider: "Dirección General del Catastro",
          license: "Condiciones de uso Catastro / CC-BY 4.0"
        },
        osm_upload_policy: "human_review_required_never_auto_uploaded"
      }
    },
    ...overrides
  };
}

function makeMessage(features: GeoJSONFeature[] = [makeApprovedFeature()]): ExtensionProposalTransferMessage {
  return {
    channel: BRIDGE_CHANNEL,
    version: BRIDGE_PROTOCOL_VERSION,
    type: "TRANSFER_APPROVED_PROPOSALS",
    payload: {
      projectId: "proj-1",
      zoneId: "valle-del-jerte",
      exportedAt: "2026-12-28T10:05:00.000Z",
      approvedCount: features.length,
      featureCollection: {
        type: "FeatureCollection",
        features
      },
      autoUploadAllowed: false
    }
  };
}

function createMemoryStorage(): ChromeStorageAreaLike {
  const store = new Map<string, unknown>();
  return {
    async get(keys) {
      const list = Array.isArray(keys) ? keys : [keys];
      const out: Record<string, unknown> = {};
      for (const k of list) {
        if (store.has(k)) out[k] = store.get(k);
      }
      return out;
    },
    async set(items) {
      for (const [k, v] of Object.entries(items)) store.set(k, v);
    },
    async remove(keys) {
      const list = Array.isArray(keys) ? keys : [keys];
      for (const k of list) store.delete(k);
    }
  };
}

describe("extension protocol validation", () => {
  it("allows local EarthDetail origins and blocks untrusted origins", () => {
    expect(isAllowedEarthDetailOrigin("http://localhost:5173")).toBe(true);
    expect(isAllowedEarthDetailOrigin("http://127.0.0.1:4173")).toBe(true);
    expect(isAllowedEarthDetailOrigin("https://evil.example")).toBe(false);
    expect(isAllowedEarthDetailOrigin("javascript:alert(1)")).toBe(false);
    expect(isAllowedEarthDetailOrigin("https://earthdetail.app", ["https://earthdetail.app"])).toBe(true);
  });

  it("accepts valid human-approved proposal transfer payloads", () => {
    const msg = makeMessage();
    expect(isValidTransferMessage(msg)).toBe(true);

    const summary = summarizeProposalFeature(msg.payload.featureCollection.features[0], 0);
    expect(summary.id).toBe("cand-abc123");
    expect(summary.title).toBe("Nave agrícola");
    expect(summary.source).toBe("Dirección General del Catastro");
    expect(summary.confidence).toBe("87%");
    expect(summary.centroid).not.toBeNull();
  });

  it("rejects messages that attempt autoUploadAllowed !== false or unreviewed features", () => {
    const autoUpload = structuredClone(makeMessage()) as unknown as Record<string, Record<string, unknown>>;
    autoUpload.payload.autoUploadAllowed = true;
    expect(isValidTransferMessage(autoUpload)).toBe(false);

    const unreviewed = makeApprovedFeature();
    ((unreviewed.properties as Record<string, Record<string, unknown>>)._earthdetail).review_status = "proposed";
    expect(isValidTransferMessage(makeMessage([unreviewed]))).toBe(false);

    const mismatchedCount = makeMessage();
    mismatchedCount.payload.approvedCount = 99;
    expect(isValidTransferMessage(mismatchedCount)).toBe(false);
  });

  it("stores, inspects, and clears approved batches via service worker handler", async () => {
    const storage = createMemoryStorage();
    const msg = makeMessage();

    const blocked = await handleRuntimeRequest(
      { kind: "STORE_PROPOSAL_BATCH", origin: "https://evil.example", message: msg },
      storage
    );
    expect(blocked.ok).toBe(false);

    const stored = await handleRuntimeRequest(
      { kind: "STORE_PROPOSAL_BATCH", origin: "http://127.0.0.1:5173", message: msg },
      storage,
      () => "2026-12-28T10:06:00.000Z"
    );
    expect(stored.ok).toBe(true);
    expect(stored.batch?.approvedCount).toBe(1);
    expect(stored.batch?.autoUploadAllowed).toBe(false);

    const toggled = await handleRuntimeRequest({ kind: "TOGGLE_INSPECTED", proposalId: "cand-abc123" }, storage);
    expect(toggled.ok).toBe(true);
    expect(toggled.batch?.inspectedIds).toEqual(["cand-abc123"]);

    const cleared = await handleRuntimeRequest({ kind: "CLEAR_PROPOSAL_BATCH" }, storage);
    expect(cleared.ok).toBe(true);
    expect(cleared.batch).toBeNull();
  });
});
