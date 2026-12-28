import { describe, expect, it } from "vitest";
import { compareFeatureCollections } from "../src/feature-comparison";

const collection = (...features: GeoJSON.Feature[]): GeoJSON.FeatureCollection => ({ type: "FeatureCollection", features });
const square = (x: number, y: number, size = 0.0001): GeoJSON.Feature => ({
  type: "Feature", properties: {}, geometry: {
    type: "Polygon", coordinates: [[[x,y],[x+size,y],[x+size,y+size],[x,y+size],[x,y]]]
  }
});

describe("compareFeatureCollections", () => {
  it("matches the same building when its footprint is slightly shifted", () => {
    const result = compareFeatureCollections(collection(square(-6.1, 40.1)), collection(square(-6.100005, 40.100005)));
    expect(result.matches).toHaveLength(1);
    expect(result.sourceOnly).toEqual([]);
    expect(result.targetOnly).toEqual([]);
    expect(result.matches[0].confidence).toBe("high");
  });

  it("reports features that exist only in one source", () => {
    const result = compareFeatureCollections(
      collection(square(-6.1, 40.1), square(-6.2, 40.2)),
      collection(square(-6.100005, 40.100005), square(-6.3, 40.3))
    );
    expect(result.matches).toHaveLength(1);
    expect(result.sourceOnly).toEqual([1]);
    expect(result.targetOnly).toEqual([1]);
  });

  it("does not match distant buildings", () => {
    const result = compareFeatureCollections(collection(square(-6.1, 40.1)), collection(square(-6.2, 40.2)));
    expect(result.matches).toHaveLength(0);
    expect(result.sourceOnly).toEqual([0]);
    expect(result.targetOnly).toEqual([0]);
  });

  it("uses the spatial index to match features among a large dispersed collection", () => {
    const source = collection(...Array.from({ length: 250 }, (_, index) => square(-7 + index * 0.002, 39.5)));
    const target = collection(...Array.from({ length: 250 }, (_, index) => square(-7 + index * 0.002 + 0.000002, 39.500002)));
    const result = compareFeatureCollections(source, target);
    expect(result.matches).toHaveLength(250);
    expect(result.sourceOnly).toEqual([]);
    expect(result.targetOnly).toEqual([]);
  });

  it("rejects non-finite comparison thresholds", () => {
    expect(() => compareFeatureCollections(collection(), collection(), { maximumCentroidDistanceMeters: Number.NaN })).toThrow(/umbrales/);
  });

  it("rejects invalid comparison thresholds", () => {
    expect(() => compareFeatureCollections(collection(), collection(), { minimumBoundsOverlap: 2 })).toThrow(/umbrales/);
  });
});
