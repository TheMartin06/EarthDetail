import { describe, expect, it } from "vitest";
import { compareFeatureCollections } from "../src/feature-comparison";

const collection = (...features: GeoJSON.Feature[]): GeoJSON.FeatureCollection => ({ type: "FeatureCollection", features });
const square = (x: number, y: number, size = 0.0001): GeoJSON.Feature => ({
  type: "Feature", properties: {}, geometry: {
    type: "Polygon", coordinates: [[[x, y], [x + size, y], [x + size, y + size], [x, y + size], [x, y]]]
  }
});
const rect = (minX: number, minY: number, maxX: number, maxY: number): GeoJSON.Feature => ({
  type: "Feature", properties: {}, geometry: {
    type: "Polygon", coordinates: [[[minX, minY], [maxX, minY], [maxX, maxY], [minX, maxY], [minX, minY]]]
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

  it("does not miss wide overlapping target polygons starting further west than maxDistance", () => {
    // Target starts ~40m west of source (well beyond default 12m maxDistance) yet overlaps source strongly.
    const wideTarget = rect(-6.3008, 40.2974, -6.3000, 40.2976);
    const overlappingSource = rect(-6.3003, 40.2974, -6.3000, 40.2976);
    const result = compareFeatureCollections(collection(overlappingSource), collection(wideTarget));
    expect(result.matches).toHaveLength(1);
    expect(result.sourceOnly).toEqual([]);
    expect(result.targetOnly).toEqual([]);
  });

  it("matches identical and nearby Point features", () => {
    const point = (x: number, y: number): GeoJSON.Feature => ({
      type: "Feature", properties: {}, geometry: { type: "Point", coordinates: [x, y] }
    });
    const result = compareFeatureCollections(
      collection(point(-6.3, 40.29), point(-6.31, 40.30)),
      collection(point(-6.3, 40.29), point(-6.31002, 40.30002))
    );
    expect(result.matches).toHaveLength(2);
    expect(result.matches[0].confidence).toBe("high");
    expect(result.sourceOnly).toEqual([]);
    expect(result.targetOnly).toEqual([]);
  });

  it("matches overlapping LineString features and does not auto-match Point to Polygon", () => {
    const lineA: GeoJSON.Feature = {
      type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: [[-6.3, 40.29], [-6.2995, 40.29]] }
    };
    const lineB: GeoJSON.Feature = {
      type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: [[-6.3, 40.29002], [-6.2995, 40.29002]] }
    };
    const lineResult = compareFeatureCollections(collection(lineA), collection(lineB));
    expect(lineResult.matches).toHaveLength(1);

    const pointInPoly: GeoJSON.Feature = {
      type: "Feature", properties: {}, geometry: { type: "Point", coordinates: [-6.09995, 40.10005] }
    };
    const mixedResult = compareFeatureCollections(collection(pointInPoly), collection(square(-6.1, 40.1)));
    expect(mixedResult.matches).toHaveLength(0);
    expect(mixedResult.sourceOnly).toEqual([0]);
    expect(mixedResult.targetOnly).toEqual([0]);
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
