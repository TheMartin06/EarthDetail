import { describe, expect, it } from "vitest";
import {
  buildAcceptedCandidatesExport,
  createReviewCandidate,
  decideReviewCandidate,
  reopenReviewCandidate
} from "../src/core/review-queue";
import type { ProvenanceMetadata } from "../src/core/types";

const sampleProvenance: ProvenanceMetadata = {
  provider: "Dirección General del Catastro",
  product: "INSPIRE Buildings",
  licence: "CC BY 4.0",
  attribution: "© DG Catastro",
  acquiredAt: "2026-12-28T00:00:00.000Z",
  sourceCrs: "EPSG:4326",
  sha256: "a".repeat(64),
  evidenceClass: "observed",
  quality: {
    spatialResolution: "escala 1:1000",
    positionalAccuracy: "±0.5 m estimado",
    limitations: ["Geometría catastral no equivale automáticamente a levantamiento topográfico."]
  },
  processing: ["Importado en EarthDetail Web"]
};

const sampleFeature: GeoJSON.Feature = {
  type: "Feature",
  id: "b-1",
  properties: { building: "house" },
  geometry: {
    type: "Polygon",
    coordinates: [[[-6.301, 40.297], [-6.300, 40.297], [-6.300, 40.298], [-6.301, 40.298], [-6.301, 40.297]]]
  }
};

describe("browser human review queue", () => {
  it("creates deterministic candidate IDs for identical geometry and properties", async () => {
    const first = await createReviewCandidate({
      projectId: "azabal-pilot",
      zoneId: "azabal-core",
      sourceLayerId: "layer-1",
      sourceLabel: "Catastro",
      feature: sampleFeature,
      provenance: sampleProvenance,
      now: "2026-12-28T10:00:00.000Z"
    });
    const second = await createReviewCandidate({
      projectId: "azabal-pilot",
      zoneId: "azabal-core",
      sourceLayerId: "layer-2",
      sourceLabel: "Catastro",
      feature: sampleFeature,
      provenance: sampleProvenance,
      now: "2026-12-28T11:00:00.000Z"
    });
    expect(first.candidateId).toBe(second.candidateId);
    expect(first.status).toBe("proposed");
    expect(first.history).toHaveLength(1);
  });

  it("records explicit accept/reject audit trail and only exports accepted candidates", async () => {
    const proposed = await createReviewCandidate({
      projectId: "azabal-pilot",
      zoneId: "azabal-core",
      sourceLayerId: "layer-1",
      sourceLabel: "Catastro",
      feature: sampleFeature,
      provenance: sampleProvenance,
      confidence: 0.92
    });
    const rejectedBase = await createReviewCandidate({
      projectId: "azabal-pilot",
      zoneId: "azabal-core",
      sourceLayerId: "layer-1",
      sourceLabel: "AI-Candidate",
      feature: {
        type: "Feature",
        id: "b-2",
        properties: { building: "shed" },
        geometry: { type: "Point", coordinates: [-6.3005, 40.2975] }
      },
      provenance: { ...sampleProvenance, evidenceClass: "detected" },
      confidence: 0.45
    });

    const accepted = decideReviewCandidate(proposed, "accepted", "Verificado sobre PNOA 2025");
    const rejected = decideReviewCandidate(rejectedBase, "rejected", "Sombra falsa");

    expect(() => decideReviewCandidate(accepted, "rejected")).toThrow(/proposed/);
    const reopened = reopenReviewCandidate(rejected, "Reevaluar con nuevas fotos");
    expect(reopened.status).toBe("proposed");
    expect(reopened.history).toHaveLength(3);

    const exported = buildAcceptedCandidatesExport([accepted, rejected, reopened]);
    expect(exported.features).toHaveLength(1);
    const meta = exported.features[0].properties?._earthdetail;
    expect(meta.review_status).toBe("accepted");
    expect(meta.osm_upload_policy).toBe("human_review_required_never_auto_uploaded");
    expect(meta.provenance.quality.positionalAccuracy).toBe("±0.5 m estimado");
    expect(meta.review_history).toHaveLength(2);
    // Input candidate properties remain unmutated
    expect(accepted.feature.properties).toEqual({ building: "house" });
  });
});
