import { describe, expect, it } from "vitest";
import { buildExtensionTransferMessage, isValidBridgeMessage } from "../src/bridge/extension-bridge";
import { createReviewCandidate, decideReviewCandidate } from "../src/core/review-queue";
import type { ProvenanceMetadata } from "../src/core/types";

const prov: ProvenanceMetadata = {
  provider: "OSM",
  product: "Snapshot",
  licence: "ODbL 1.0",
  attribution: "© OSM",
  acquiredAt: "2026-12-28T00:00:00Z",
  sourceCrs: "EPSG:4326",
  evidenceClass: "observed",
  quality: { limitations: [] },
  processing: []
};

describe("Web-to-Extension messaging bridge", () => {
  it("transfers only explicitly human-accepted proposals with autoUploadAllowed=false", async () => {
    const proposed = await createReviewCandidate({
      projectId: "azabal-pilot",
      zoneId: "azabal-core",
      sourceLayerId: "l1",
      sourceLabel: "Catastro",
      feature: { type: "Feature", id: "1", properties: {}, geometry: { type: "Point", coordinates: [-6.3, 40.29] } },
      provenance: prov
    });
    const accepted = decideReviewCandidate(proposed, "accepted", "OK");
    const msg = buildExtensionTransferMessage("azabal-pilot", "azabal-core", [accepted, proposed]);

    expect(isValidBridgeMessage(msg)).toBe(true);
    expect(msg.payload.approvedCount).toBe(1);
    expect(msg.payload.autoUploadAllowed).toBe(false);
    expect(isValidBridgeMessage({ ...msg, payload: { ...msg.payload, autoUploadAllowed: true } })).toBe(false);
  });
});
