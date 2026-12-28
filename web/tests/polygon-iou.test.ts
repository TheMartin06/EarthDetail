import { describe, expect, it } from "vitest";
import { computeExactPolygonIoU } from "../src/polygon-iou";

const lShape = (x: number, y: number, s = 0.0002): GeoJSON.Polygon => ({
  type: "Polygon",
  coordinates: [[
    [x, y],
    [x + s, y],
    [x + s, y + s * 0.4],
    [x + s * 0.4, y + s * 0.4],
    [x + s * 0.4, y + s],
    [x, y + s],
    [x, y]
  ]]
});

const notchSquare = (x: number, y: number, s = 0.0002): GeoJSON.Polygon => ({
  type: "Polygon",
  coordinates: [[
    [x + s * 0.5, y + s * 0.5],
    [x + s, y + s * 0.5],
    [x + s, y + s],
    [x + s * 0.5, y + s],
    [x + s * 0.5, y + s * 0.5]
  ]]
});

const courtyardBlock = (x: number, y: number, s = 0.0002): GeoJSON.Polygon => ({
  type: "Polygon",
  coordinates: [
    // Outer square
    [[x, y], [x + s, y], [x + s, y + s], [x, y + s], [x, y]],
    // Inner courtyard hole (50% x 50% = 25% of outer area)
    [[x + s * 0.25, y + s * 0.25], [x + s * 0.75, y + s * 0.25], [x + s * 0.75, y + s * 0.75], [x + s * 0.25, y + s * 0.75], [x + s * 0.25, y + s * 0.25]]
  ]
});

const courtyardInner = (x: number, y: number, s = 0.0002): GeoJSON.Polygon => ({
  type: "Polygon",
  coordinates: [[
    [x + s * 0.25, y + s * 0.25],
    [x + s * 0.75, y + s * 0.25],
    [x + s * 0.75, y + s * 0.75],
    [x + s * 0.25, y + s * 0.75],
    [x + s * 0.25, y + s * 0.25]
  ]]
});

describe("computeExactPolygonIoU", () => {
  it("returns 1 for identical concave L-shaped buildings", () => {
    const poly = lShape(-6.3, 40.3);
    const iou = computeExactPolygonIoU(poly, poly, 40.3);
    expect(iou).not.toBeNull();
    expect(iou!).toBeCloseTo(1, 5);
  });

  it("returns 0 for a disjoint building sitting inside the concave notch of an L-shaped building", () => {
    const a = lShape(-6.3, 40.3);
    const b = notchSquare(-6.3, 40.3);
    const iou = computeExactPolygonIoU(a, b, 40.3);
    expect(iou).toBe(0);
  });

  it("handles courtyard holes accurately via inclusion-exclusion", () => {
    const ringBlock = courtyardBlock(-6.3, 40.3);
    const solidOuter: GeoJSON.Polygon = {
      type: "Polygon",
      coordinates: [ringBlock.coordinates[0]]
    };
    // Ring block area is 0.75 of solid outer square; intersection is 0.75; union is 1.0 => IoU = 0.75
    const iouSolid = computeExactPolygonIoU(ringBlock, solidOuter, 40.3);
    expect(iouSolid).not.toBeNull();
    expect(iouSolid!).toBeCloseTo(0.75, 4);

    // Building completely inside the courtyard hole has exact 0 intersection with the ring block!
    const inner = courtyardInner(-6.3, 40.3);
    const iouHole = computeExactPolygonIoU(ringBlock, inner, 40.3);
    expect(iouHole).toBe(0);
  });

  it("supports MultiPolygon footprints accurately", () => {
    const a = lShape(-6.3, 40.3);
    const b = notchSquare(-6.3, 40.3);
    const multi: GeoJSON.MultiPolygon = {
      type: "MultiPolygon",
      coordinates: [a.coordinates, b.coordinates]
    };
    const iou = computeExactPolygonIoU(multi, multi, 40.3);
    expect(iou).not.toBeNull();
    expect(iou!).toBeCloseTo(1, 5);
  });
});
