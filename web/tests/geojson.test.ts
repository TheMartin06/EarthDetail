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
    })).toThrow(/WGS84|Posición GeoJSON/);
  });

  it("rejects non-finite coordinates", () => {
    expect(() => validateFeatureCollection({
      type: "FeatureCollection",
      features: [{ type: "Feature", properties: {}, geometry: { type: "Point", coordinates: [Number.NaN, 40] } }]
    })).toThrow(/WGS84|Posición GeoJSON/);
  });

  it("rejects a declared projected CRS", () => {
    expect(() => validateFeatureCollection({
      type: "FeatureCollection",
      crs: { type: "name", properties: { name: "EPSG:25829" } },
      features: []
    })).toThrow(/EPSG:4326/);
  });

  it("accepts an explicit CRS84 declaration", () => {
    expect(validateFeatureCollection({
      type: "FeatureCollection",
      crs: { type: "name", properties: { name: "CRS:84" } },
      features: []
    }).features).toHaveLength(0);
  });

  it("rejects a non-finite altitude ordinate", () => {
    expect(() => validateFeatureCollection({
      type: "FeatureCollection",
      features: [{ type: "Feature", properties: {}, geometry: { type: "Point", coordinates: [-6.3, 40.2, Number.POSITIVE_INFINITY] } }]
    })).toThrow(/Posición GeoJSON/);
  });

  it("rejects empty nested coordinate arrays", () => {
    expect(() => validateFeatureCollection({
      type: "FeatureCollection",
      features: [{ type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: [] } }]
    })).toThrow(/Coordenadas GeoJSON/);
  });

});