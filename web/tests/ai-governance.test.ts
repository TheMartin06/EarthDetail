import { describe, expect, it } from "vitest";
import { AIGovernanceRunner, type AIDetectionRequest } from "../src/ai/ai-adapter";
import { GenericVisionAPIAdapter } from "../src/ai/providers/http-vision-adapter";

const baseRequest: AIDetectionRequest = {
  zoneId: "azabal-core",
  bounds: [-6.306, 40.294, -6.294, 40.301],
  targetClasses: ["building", "wall_fence"],
  sourceImageryLabel: "PNOA 2025",
  sourceImageryDate: "2025-05-23",
  containsPrivateUserData: false,
  containsUserPhotos: true
};

describe("API-first AI governance and decoupled provider adapter", () => {
  it("blocks external AI calls without explicit user consent or photo consent", async () => {
    let networkCalled = false;
    const adapter = new GenericVisionAPIAdapter({
      id: "free-vision-api",
      displayName: "Demo Vision API",
      endpointUrl: "https://vision.example.org/v1/detect",
      model: "geo-det-v1",
      modelVersion: "1.0.0",
      pricingTier: "free",
      costPerRequestUsd: 0,
      fetchImpl: (async () => {
        networkCalled = true;
        return new Response(JSON.stringify({ detections: [] }), { status: 200 });
      }) as unknown as typeof fetch
    });

    const runner = new AIGovernanceRunner(0);
    await expect(
      runner.runDetection(adapter, baseRequest, {
        granted: false,
        providerId: "free-vision-api",
        grantedAt: "2026-12-28T00:00:00Z",
        allowsPrivateUserData: false,
        allowsUserPhotos: false
      })
    ).rejects.toThrow(/Consentimiento explícito/);
    expect(networkCalled).toBe(false);

    await expect(
      runner.runDetection(adapter, baseRequest, {
        granted: true,
        providerId: "free-vision-api",
        grantedAt: "2026-12-28T00:00:00Z",
        allowsPrivateUserData: false,
        allowsUserPhotos: false
      })
    ).rejects.toThrow(/fotografías/);
    expect(networkCalled).toBe(false);
  });

  it("enforces session spending caps and attaches full AI traceability metadata", async () => {
    const adapter = new GenericVisionAPIAdapter({
      id: "lowcost-api",
      displayName: "LowCost GeoVision",
      endpointUrl: "https://api.geovision.example.org/detect",
      model: "buildings-v2",
      modelVersion: "2.1.0",
      pricingTier: "low-cost",
      costPerRequestUsd: 0.02,
      fetchImpl: (async () =>
        new Response(JSON.stringify({
          actual_cost_usd: 0.02,
          detections: [{
            class: "building",
            confidence: 0.88,
            geometry: { type: "Point", coordinates: [-6.3, 40.297] }
          }]
        }), { status: 200 })
      ) as unknown as typeof fetch
    });

    const runner = new AIGovernanceRunner(0.03);
    const consent = {
      granted: true,
      providerId: "lowcost-api",
      grantedAt: "2026-12-28T00:00:00Z",
      allowsPrivateUserData: false,
      allowsUserPhotos: true
    };

    const first = await runner.runDetection(adapter, baseRequest, consent);
    expect(first.detections).toHaveLength(1);
    expect(first.detections[0].provenance.evidenceClass).toBe("detected");
    expect(first.detections[0].provenance.aiTrace?.model).toBe("buildings-v2");
    expect(first.detections[0].provenance.quality.detectionUncertainty).toBeCloseTo(0.12, 3);
    expect(runner.getSpendingState().spentSessionUsd).toBeCloseTo(0.02, 5);

    // Second run ($0.02) exceeds remaining cap ($0.01) and must be blocked before calling API
    await expect(runner.runDetection(adapter, baseRequest, consent)).rejects.toThrow(/límite de gasto/);
  });

  it("rejects insecure HTTP and loopback/private SSRF endpoints", () => {
    expect(() => new GenericVisionAPIAdapter({
      id: "bad-http",
      displayName: "Bad",
      endpointUrl: "http://vision.example.org/detect",
      model: "m",
      modelVersion: "1",
      pricingTier: "free",
      costPerRequestUsd: 0
    })).toThrow(/HTTPS/);

    expect(() => new GenericVisionAPIAdapter({
      id: "bad-ssrf",
      displayName: "SSRF",
      endpointUrl: "https://127.0.0.1/detect",
      model: "m",
      modelVersion: "1",
      pricingTier: "free",
      costPerRequestUsd: 0
    })).toThrow(/local\/privada/);
  });
});
