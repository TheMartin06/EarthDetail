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

  it("accepts an explicit CRS84 declaration and null CRS", () => {
    expect(validateFeatureCollection({
      type: "FeatureCollection",
      crs: { type: "name", properties: { name: "CRS:84" } },
      features: []
    }).features).toHaveLength(0);
    expect(validateFeatureCollection({
      type: "FeatureCollection",
      crs: null,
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

  it("rejects unknown geometry types", () => {
    expect(() => validateFeatureCollection({
      type: "FeatureCollection",
      features: [{ type: "Feature", properties: {}, geometry: { type: "Circle", coordinates: [-6.3, 40.2] } }]
    })).toThrow(/Tipo de geometría no compatible/);
  });

  it("rejects wrong coordinate nesting depth per geometry type", () => {
    expect(() => validateFeatureCollection({
      type: "FeatureCollection",
      features: [{ type: "Feature", properties: {}, geometry: { type: "Point", coordinates: [[-6.3, 40.2]] } }]
    })).toThrow(/Posición GeoJSON/);
    expect(() => validateFeatureCollection({
      type: "FeatureCollection",
      features: [{ type: "Feature", properties: {}, geometry: { type: "Polygon", coordinates: [-6.3, 40.2] } }]
    })).toThrow(/Coordenadas GeoJSON/);
  });

  it("rejects single-vertex LineStrings and unclosed Polygon rings", () => {
    expect(() => validateFeatureCollection({
      type: "FeatureCollection",
      features: [{ type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: [[-6.3, 40.2]] } }]
    })).toThrow(/Coordenadas GeoJSON/);
    expect(() => validateFeatureCollection({
      type: "FeatureCollection",
      features: [{
        type: "Feature",
        properties: {},
        geometry: {
          type: "Polygon",
          coordinates: [[[-6.3, 40.2], [-6.29, 40.2], [-6.29, 40.21], [-6.3, 40.21]]]
        }
      }]
    })).toThrow(/Anillo de polígono sin cerrar/);
  });

  it("rejects excessively nested GeometryCollections to prevent stack overflow", () => {
    let nested: Record<string, unknown> = { type: "Point", coordinates: [-6.3, 40.2] };
    for (let i = 0; i < 40; i++) {
      nested = { type: "GeometryCollection", geometries: [nested] };
    }
    expect(() => validateFeatureCollection({
      type: "FeatureCollection",
      features: [{ type: "Feature", properties: {}, geometry: nested }]
    })).toThrow(/demasiado anidada/);
  });
});