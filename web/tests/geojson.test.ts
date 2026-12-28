import { describe, expect, it } from "vitest";
import { validateFeatureCollection } from "../src/geojson";

describe("validateFeatureCollection", () => {
  it("accepts a valid WGS84 feature collection", () => {
    expect(validateFeatureCollection({
      type: "FeatureCollection",
      features: [{ type: "Feature", properties: {}, geometry: { type: "Point", coordinates: [-6.3, 40.29] } }]
    }).features).toHaveLength(1);
  });

  it("rejects coordinates outside WGS84", () => {
    expect(() => validateFeatureCollection({
      type: "FeatureCollection",
      features: [{ type: "Feature", properties: {}, geometry: { type: "Point", coordinates: [500000, 4460000] } }]
    })).toThrow(/WGS84/);
  });

  it("rejects non-finite coordinates", () => {
    expect(() => validateFeatureCollection({
      type: "FeatureCollection",
      features: [{ type: "Feature", properties: {}, geometry: { type: "Point", coordinates: [Number.NaN, 40] } }]
    })).toThrow(/WGS84/);
  });
});