import { EARTH_RADIUS_METERS, toRadians } from "./geometry-metrics";

export type Point2D = [number, number];
export type Triangle2D = [Point2D, Point2D, Point2D];

const EPSILON = 1e-9;
const MAX_RING_VERTICES = 512;

export function projectToLocalXY(
  position: GeoJSON.Position,
  referenceLatitude: number,
  originLon = 0,
  originLat = 0
): Point2D {
  const cosLat = Math.max(1e-6, Math.cos(toRadians(referenceLatitude)));
  return [
    EARTH_RADIUS_METERS * toRadians(position[0] - originLon) * cosLat,
    EARTH_RADIUS_METERS * toRadians(position[1] - originLat)
  ];
}

function cross(a: Point2D, b: Point2D, c: Point2D): number {
  return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
}

export function signedRingArea(ring: Point2D[]): number {
  let area = 0;
  for (let i = 0; i < ring.length; i++) {
    const a = ring[i];
    const b = ring[(i + 1) % ring.length];
    area += a[0] * b[1] - b[0] * a[1];
  }
  return area * 0.5;
}

function normalizeRingCCW(
  rawRing: GeoJSON.Position[],
  referenceLatitude: number,
  originLon: number,
  originLat: number
): Point2D[] | null {
  const limit =
    rawRing.length > 1 &&
    rawRing[0][0] === rawRing[rawRing.length - 1][0] &&
    rawRing[0][1] === rawRing[rawRing.length - 1][1]
      ? rawRing.length - 1
      : rawRing.length;
  if (limit < 3 || limit > MAX_RING_VERTICES) return null;

  const projected: Point2D[] = [];
  for (let i = 0; i < limit; i++) {
    const pos = rawRing[i];
    if (pos.length < 2 || !Number.isFinite(pos[0]) || !Number.isFinite(pos[1])) return null;
    const pt = projectToLocalXY(pos, referenceLatitude, originLon, originLat);
    const prev = projected[projected.length - 1];
    if (!prev || Math.hypot(pt[0] - prev[0], pt[1] - prev[1]) > EPSILON) {
      projected.push(pt);
    }
  }
  // Drop closing duplicate if distance to first point is negligible
  if (projected.length > 1) {
    const first = projected[0];
    const last = projected[projected.length - 1];
    if (Math.hypot(first[0] - last[0], first[1] - last[1]) <= EPSILON) {
      projected.pop();
    }
  }
  if (projected.length < 3) return null;

  const area = signedRingArea(projected);
  if (Math.abs(area) <= EPSILON) return null;
  if (area < 0) projected.reverse();

  // Remove strictly collinear consecutive vertices to avoid degenerate ears
  const cleaned: Point2D[] = [];
  for (let i = 0; i < projected.length; i++) {
    const prev = projected[(i - 1 + projected.length) % projected.length];
    const curr = projected[i];
    const next = projected[(i + 1) % projected.length];
    if (Math.abs(cross(prev, curr, next)) > EPSILON) {
      cleaned.push(curr);
    }
  }
  return cleaned.length >= 3 ? cleaned : null;
}

function pointInTriangle(p: Point2D, a: Point2D, b: Point2D, c: Point2D): boolean {
  const c1 = cross(a, b, p);
  const c2 = cross(b, c, p);
  const c3 = cross(c, a, p);
  return c1 >= -EPSILON && c2 >= -EPSILON && c3 >= -EPSILON;
}

/**
 * Triangulates a simple CCW polygon ring via ear-clipping.
 * Returns null if the polygon is degenerate or self-intersecting.
 */
export function triangulateRing(ccwRing: Point2D[]): Triangle2D[] | null {
  if (ccwRing.length < 3) return null;
  if (ccwRing.length === 3) return [[ccwRing[0], ccwRing[1], ccwRing[2]]];

  const indices = ccwRing.map((_, i) => i);
  const triangles: Triangle2D[] = [];
  const maxSteps = indices.length * indices.length + 10;
  let steps = 0;

  while (indices.length > 3) {
    if (++steps > maxSteps) return null;
    let earFound = false;

    for (let i = 0; i < indices.length; i++) {
      const prevIdx = indices[(i - 1 + indices.length) % indices.length];
      const currIdx = indices[i];
      const nextIdx = indices[(i + 1) % indices.length];

      const a = ccwRing[prevIdx];
      const b = ccwRing[currIdx];
      const c = ccwRing[nextIdx];

      // Must be strictly convex
      if (cross(a, b, c) <= EPSILON) continue;

      let containsOther = false;
      for (let j = 0; j < indices.length; j++) {
        const testIdx = indices[j];
        if (testIdx === prevIdx || testIdx === currIdx || testIdx === nextIdx) continue;
        if (pointInTriangle(ccwRing[testIdx], a, b, c)) {
          containsOther = true;
          break;
        }
      }

      if (!containsOther) {
        triangles.push([a, b, c]);
        indices.splice(i, 1);
        earFound = true;
        break;
      }
    }

    if (!earFound) return null;
  }

  triangles.push([ccwRing[indices[0]], ccwRing[indices[1]], ccwRing[indices[2]]]);
  return triangles;
}

function lineIntersection(s: Point2D, e: Point2D, clipA: Point2D, clipB: Point2D): Point2D {
  const dx = e[0] - s[0];
  const dy = e[1] - s[1];
  const cx = clipB[0] - clipA[0];
  const cy = clipB[1] - clipA[1];
  const denom = dx * cy - dy * cx;
  if (Math.abs(denom) <= EPSILON) return e;
  const t = ((clipA[0] - s[0]) * cy - (clipA[1] - s[1]) * cx) / denom;
  return [s[0] + t * dx, s[1] + t * dy];
}

/**
 * Computes exact intersection area of two CCW triangles using Sutherland-Hodgman clipping.
 */
export function triangleIntersectionArea(subject: Triangle2D, clip: Triangle2D): number {
  let output: Point2D[] = [subject[0], subject[1], subject[2]];

  for (let edge = 0; edge < 3; edge++) {
    const clipA = clip[edge];
    const clipB = clip[(edge + 1) % 3];
    const input = output;
    output = [];
    if (input.length === 0) return 0;

    let s = input[input.length - 1];
    for (const e of input) {
      const eInside = cross(clipA, clipB, e) >= -EPSILON;
      const sInside = cross(clipA, clipB, s) >= -EPSILON;
      if (eInside) {
        if (!sInside) output.push(lineIntersection(s, e, clipA, clipB));
        output.push(e);
      } else if (sInside) {
        output.push(lineIntersection(s, e, clipA, clipB));
      }
      s = e;
    }
  }

  if (output.length < 3) return 0;
  return Math.max(0, signedRingArea(output));
}

interface TriangulatedRing {
  triangles: Triangle2D[];
  area: number;
  minX: number;
  minY: number;
  maxX: number;
  maxY: number;
}

interface TriangulatedPolygon {
  outer: TriangulatedRing;
  holes: TriangulatedRing[];
  area: number;
}

function buildTriangulatedRing(
  rawRing: GeoJSON.Position[],
  referenceLatitude: number,
  originLon: number,
  originLat: number
): TriangulatedRing | null {
  const ccw = normalizeRingCCW(rawRing, referenceLatitude, originLon, originLat);
  if (!ccw) return null;
  const triangles = triangulateRing(ccw);
  if (!triangles) return null;

  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  for (const [x, y] of ccw) {
    if (x < minX) minX = x;
    if (y < minY) minY = y;
    if (x > maxX) maxX = x;
    if (y > maxY) maxY = y;
  }
  return { triangles, area: signedRingArea(ccw), minX, minY, maxX, maxY };
}

function triangulatedRingsIntersectionArea(a: TriangulatedRing, b: TriangulatedRing): number {
  if (a.maxX <= b.minX || b.maxX <= a.minX || a.maxY <= b.minY || b.maxY <= a.minY) {
    return 0;
  }
  let total = 0;
  for (const ta of a.triangles) {
    const aMinX = Math.min(ta[0][0], ta[1][0], ta[2][0]);
    const aMaxX = Math.max(ta[0][0], ta[1][0], ta[2][0]);
    const aMinY = Math.min(ta[0][1], ta[1][1], ta[2][1]);
    const aMaxY = Math.max(ta[0][1], ta[1][1], ta[2][1]);
    for (const tb of b.triangles) {
      const bMinX = Math.min(tb[0][0], tb[1][0], tb[2][0]);
      const bMaxX = Math.max(tb[0][0], tb[1][0], tb[2][0]);
      if (aMaxX <= bMinX || bMaxX <= aMinX) continue;
      const bMinY = Math.min(tb[0][1], tb[1][1], tb[2][1]);
      const bMaxY = Math.max(tb[0][1], tb[1][1], tb[2][1]);
      if (aMaxY <= bMinY || bMaxY <= aMinY) continue;
      total += triangleIntersectionArea(ta, tb);
    }
  }
  return total;
}

function extractFirstVertex(geometry: GeoJSON.Geometry | null): [number, number] | null {
  if (!geometry) return null;
  if (geometry.type === "Polygon") {
    const first = geometry.coordinates[0]?.[0];
    if (first && first.length >= 2 && Number.isFinite(first[0]) && Number.isFinite(first[1])) {
      return [first[0], first[1]];
    }
  } else if (geometry.type === "MultiPolygon") {
    const first = geometry.coordinates[0]?.[0]?.[0];
    if (first && first.length >= 2 && Number.isFinite(first[0]) && Number.isFinite(first[1])) {
      return [first[0], first[1]];
    }
  }
  return null;
}

function buildPolygonParts(
  geometry: GeoJSON.Geometry | null,
  referenceLatitude: number,
  originLon: number,
  originLat: number
): TriangulatedPolygon[] | null {
  if (!geometry) return null;
  const rawPolygons: GeoJSON.Position[][][] = [];
  if (geometry.type === "Polygon") {
    rawPolygons.push(geometry.coordinates);
  } else if (geometry.type === "MultiPolygon") {
    for (const poly of geometry.coordinates) rawPolygons.push(poly);
  } else {
    return null;
  }

  const parts: TriangulatedPolygon[] = [];
  for (const rings of rawPolygons) {
    if (!rings.length) continue;
    const outer = buildTriangulatedRing(rings[0], referenceLatitude, originLon, originLat);
    if (!outer) return null;
    const holes: TriangulatedRing[] = [];
    let holesArea = 0;
    for (let i = 1; i < rings.length; i++) {
      const hole = buildTriangulatedRing(rings[i], referenceLatitude, originLon, originLat);
      if (!hole) return null;
      holes.push(hole);
      holesArea += hole.area;
    }
    parts.push({ outer, holes, area: Math.max(0, outer.area - holesArea) });
  }
  return parts.length > 0 ? parts : null;
}

function singlePolygonIntersectionArea(p: TriangulatedPolygon, q: TriangulatedPolygon): number {
  let area = triangulatedRingsIntersectionArea(p.outer, q.outer);
  if (area <= EPSILON) return 0;

  for (const hp of p.holes) {
    area -= triangulatedRingsIntersectionArea(hp, q.outer);
  }
  for (const hq of q.holes) {
    area -= triangulatedRingsIntersectionArea(p.outer, hq);
  }
  for (const hp of p.holes) {
    for (const hq of q.holes) {
      area += triangulatedRingsIntersectionArea(hp, hq);
    }
  }
  return Math.max(0, area);
}

/**
 * Computes exact 2D Intersection-over-Union (IoU) between two Polygon or MultiPolygon
 * geometries (including concave footprints and interior courtyards/holes).
 * Returns null if exact triangulation is not applicable (e.g. non-polygon, >512 vertices,
 * or self-intersecting rings), allowing callers to gracefully fall back to bounding-box overlap.
 */
export function computeExactPolygonIoU(
  left: GeoJSON.Geometry | null,
  right: GeoJSON.Geometry | null,
  referenceLatitude: number
): number | null {
  const origin = extractFirstVertex(left);
  if (!origin) return null;
  const [originLon, originLat] = origin;

  const leftParts = buildPolygonParts(left, referenceLatitude, originLon, originLat);
  const rightParts = buildPolygonParts(right, referenceLatitude, originLon, originLat);
  if (!leftParts || !rightParts) return null;

  let leftArea = 0;
  for (const p of leftParts) leftArea += p.area;
  let rightArea = 0;
  for (const q of rightParts) rightArea += q.area;
  if (leftArea <= EPSILON || rightArea <= EPSILON) return 0;

  let intersection = 0;
  for (const p of leftParts) {
    for (const q of rightParts) {
      intersection += singlePolygonIntersectionArea(p, q);
    }
  }
  const clampedIntersection = Math.min(intersection, Math.min(leftArea, rightArea));
  const union = leftArea + rightArea - clampedIntersection;
  if (union <= EPSILON) return 0;
  return Math.max(0, Math.min(1, clampedIntersection / union));
}
