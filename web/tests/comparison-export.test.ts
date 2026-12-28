import { describe, expect, it } from "vitest";
import { buildDiscrepancyCollection } from "../src/comparison-export";
import type { FeatureComparison } from "../src/feature-comparison";

const feature = (id: string): GeoJSON.Feature => ({
  type: "Feature", id, properties: { building: true },
  geometry: { type: "Point", coordinates: [0, 0] }
});

describe("buildDiscrepancyCollection", () => {
  const comparison: FeatureComparison = {
    matches: [{ sourceIndex: 1, targetIndex: 0, boundsOverlap: 1, centroidDistanceMeters: 0, areaRatio: 1, confidence: "high" }],
    sourceOnly: [0],
    targetOnly: [1],
    ambiguousSource: [1]
  };

  it("exports unmatched and ambiguous features with source provenance", () => {
    const result = buildDiscrepancyCollection(
      { type: "FeatureCollection", features: [feature("a"), feature("b")] },
      { type: "FeatureCollection", features: [feature("c"), feature("d")] },
      comparison,
      { sourceName: "Catastro", targetName: "OSM", generatedAt: "2026-12-28T00:00:00.000Z" }
    );
    expect(result.features).toHaveLength(3);
    expect(result.features.map(item => item.properties?._earthdetail.status)).toEqual([
      "source_only", "target_only", "ambiguous_match"
    ]);
    expect(result.features[0].properties?._earthdetail.source).toBe("Catastro");
    expect(result.features[1].properties?._earthdetail.comparedAgainst).toBe("Catastro");
    expect(result.features[2].id).toBe("b");
  });

  it("does not mutate the input feature properties", () => {
    const source = { type: "FeatureCollection" as const, features: [feature("a")] };
    const target = { type: "FeatureCollection" as const, features: [] };
    buildDiscrepancyCollection(source, target, {
      matches: [], sourceOnly: [0], targetOnly: [], ambiguousSource: []
    });
    expect(source.features[0].properties).toEqual({ building: true });
  });

  it("skips missing feature indexes safely", () => {
    const result = buildDiscrepancyCollection(
      { type: "FeatureCollection", features: [] },
      { type: "FeatureCollection", features: [] },
      { matches: [], sourceOnly: [5], targetOnly: [8], ambiguousSource: [2] }
    );
    expect(result.features).toEqual([]);
  });
});
