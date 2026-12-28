import { describe, expect, it } from "vitest";
import { measureGeometry } from "../src/geometry-metrics";

describe("measureGeometry", () => {
  it("measures a line with a geodesic distance", () => {
    const result = measureGeometry({
      type: "LineString",
      coordinates: [[0, 0], [0, 1]]
    });
    expect(result.lengthMeters).toBeGreaterThan(111_000);
    expect(result.lengthMeters).toBeLessThan(112_000);
    expect(result.areaSquareMeters).toBe(0);
    expect(result.vertexCount).toBe(2);
  });

  it("measures polygon area and perimeter", () => {
    const result = measureGeometry({
      type: "Polygon",
      coordinates: [[[0, 0], [0.001, 0], [0.001, 0.001], [0, 0.001], [0, 0]]]
    });
    expect(result.areaSquareMeters).toBeGreaterThan(12_000);
    expect(result.areaSquareMeters).toBeLessThan(13_000);
    expect(result.lengthMeters).toBeGreaterThan(400);
    expect(result.vertexCount).toBe(5);
  });

  it("subtracts polygon holes from area", () => {
    const result = measureGeometry({
      type: "Polygon",
      coordinates: [
        [[0, 0], [0.002, 0], [0.002, 0.002], [0, 0.002], [0, 0]],
        [[0.0005, 0.0005], [0.0015, 0.0005], [0.0015, 0.0015], [0.0005, 0.0015], [0.0005, 0.0005]]
      ]
    });
    expect(result.areaSquareMeters).toBeGreaterThan(30_000);
    expect(result.areaSquareMeters).toBeLessThan(40_000);
  });

  it("aggregates multipart and geometry collection metrics", () => {
    const result = measureGeometry({
      type: "GeometryCollection",
      geometries: [
        { type: "Point", coordinates: [0, 0] },
        { type: "MultiLineString", coordinates: [[[0, 0], [0, 0.001]], [[0, 0], [0.001, 0]]] }
      ]
    });
    expect(result.vertexCount).toBe(5);
    expect(result.lengthMeters).toBeGreaterThan(200);
    expect(result.areaSquareMeters).toBe(0);
  });

  it("returns zero metrics for null geometry", () => {
    expect(measureGeometry(null)).toEqual({ lengthMeters: 0, areaSquareMeters: 0, vertexCount: 0 });
  });
});
