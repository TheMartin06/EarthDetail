import { measureGeometry } from "./geometry-metrics";

export interface ComparisonOptions {
  minimumBoundsOverlap?: number;
  maximumCentroidDistanceMeters?: number;
  minimumAreaRatio?: number;
}

export interface FeatureMatch {
  sourceIndex: number;
  targetIndex: number;
  boundsOverlap: number;
  centroidDistanceMeters: number;
  areaRatio: number;
  confidence: "high" | "review";
}

export interface FeatureComparison {
  matches: FeatureMatch[];
  sourceOnly: number[];
  targetOnly: number[];
  ambiguousSource: number[];
}

interface Bounds { minX: number; minY: number; maxX: number; maxY: number }
interface Summary { bounds: Bounds; centroid: [number, number]; area: number }\ninterface MeterBounds { minX: number; minY: number; maxX: number; maxY: number }\ninterface IndexedSummary { index: number; summary: Summary; bounds: MeterBounds }

const EARTH_RADIUS = 6_371_008.8;
const radians = (value: number) => value * Math.PI / 180;

function visitPositions(geometry: GeoJSON.Geometry | null, visit: (position: GeoJSON.Position) => void): void {
  if (!geometry) return;
  if (geometry.type === "GeometryCollection") {
    geometry.geometries.forEach(child => visitPositions(child, visit));
    return;
  }
  const walk = (value: unknown): void => {
    if (!Array.isArray(value)) return;
    if (typeof value[0] === "number") {
      if (value.length >= 2 && Number.isFinite(value[0]) && Number.isFinite(value[1])) visit(value as GeoJSON.Position);
      return;
    }
    value.forEach(walk);
  };
  walk(geometry.coordinates);
}

function summarize(feature: GeoJSON.Feature): Summary | null {
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  let sumX = 0, sumY = 0, count = 0;
  visitPositions(feature.geometry, ([x, y]) => {
    minX = Math.min(minX, x); minY = Math.min(minY, y);
    maxX = Math.max(maxX, x); maxY = Math.max(maxY, y);
    sumX += x; sumY += y; count++;
  });
  if (!count) return null;
  return {
    bounds: { minX, minY, maxX, maxY },
    centroid: [sumX / count, sumY / count],
    area: measureGeometry(feature.geometry).areaSquareMeters
  };
}

function localXY(position: [number, number], referenceLatitude: number): [number, number] {
  return [
    EARTH_RADIUS * radians(position[0]) * Math.cos(radians(referenceLatitude)),
    EARTH_RADIUS * radians(position[1])
  ];
}

function boundsOverlap(a: Bounds, b: Bounds): number {
  const referenceLatitude = (a.minY + a.maxY + b.minY + b.maxY) / 4;
  const [ax1, ay1] = localXY([a.minX, a.minY], referenceLatitude);
  const [ax2, ay2] = localXY([a.maxX, a.maxY], referenceLatitude);
  const [bx1, by1] = localXY([b.minX, b.minY], referenceLatitude);
  const [bx2, by2] = localXY([b.maxX, b.maxY], referenceLatitude);
  const intersection = Math.max(0, Math.min(ax2, bx2) - Math.max(ax1, bx1)) *
    Math.max(0, Math.min(ay2, by2) - Math.max(ay1, by1));
  const areaA = Math.max(0, ax2 - ax1) * Math.max(0, ay2 - ay1);
  const areaB = Math.max(0, bx2 - bx1) * Math.max(0, by2 - by1);
  const union = areaA + areaB - intersection;
  return union > 0 ? intersection / union : 0;
}

function centroidDistance(a: [number, number], b: [number, number]): number {
  return Math.hypot(...(localXY(a, (a[1] + b[1]) / 2).map((value, i) =>
    value - localXY(b, (a[1] + b[1]) / 2)[i]) as [number, number]));
}

export function compareFeatureCollections(
  source: GeoJSON.FeatureCollection,
  target: GeoJSON.FeatureCollection,
  options: ComparisonOptions = {}
): FeatureComparison {
  const minOverlap = options.minimumBoundsOverlap ?? 0.35;
  const maxDistance = options.maximumCentroidDistanceMeters ?? 12;
  const minAreaRatio = options.minimumAreaRatio ?? 0.35;
  if (minOverlap < 0 || minOverlap > 1 || maxDistance < 0 || minAreaRatio < 0 || minAreaRatio > 1) {
    throw new Error("Los umbrales de comparación no son válidos.");
  }

  const a = source.features.map(summarize);
  const b = target.features.map(summarize);
  const candidates: Array<FeatureMatch & { score: number }> = [];

  a.forEach((left, sourceIndex) => {
    if (!left) return;
    b.forEach((right, targetIndex) => {
      if (!right) return;
      const overlap = boundsOverlap(left.bounds, right.bounds);
      const distance = centroidDistance(left.centroid, right.centroid);
      const ratio = Math.min(left.area, right.area) / Math.max(left.area, right.area, 1);
      const plausible = overlap >= minOverlap || (distance <= maxDistance && ratio >= minAreaRatio);
      if (!plausible) return;
      const score = overlap * 0.65 + Math.max(0, 1 - distance / Math.max(maxDistance, 1)) * 0.25 + ratio * 0.1;
      candidates.push({
        sourceIndex, targetIndex, boundsOverlap: overlap, centroidDistanceMeters: distance,
        areaRatio: ratio, confidence: overlap >= 0.75 && distance <= maxDistance / 2 && ratio >= 0.75 ? "high" : "review",
        score
      });
    });
  });

  candidates.sort((x, y) => y.score - x.score);
  const usedSource = new Set<number>();
  const usedTarget = new Set<number>();
  const matches: FeatureMatch[] = [];
  const ambiguous = new Set<number>();
  for (const candidate of candidates) {
    if (usedSource.has(candidate.sourceIndex) || usedTarget.has(candidate.targetIndex)) continue;
    const competing = candidates.some(other => other.sourceIndex === candidate.sourceIndex &&
      other.targetIndex !== candidate.targetIndex && candidate.score - other.score < 0.08);
    if (competing) ambiguous.add(candidate.sourceIndex);
    usedSource.add(candidate.sourceIndex);
    usedTarget.add(candidate.targetIndex);
    const { score: _score, ...match } = candidate;
    matches.push(match);
  }

  return {
    matches,
    sourceOnly: source.features.map((_, index) => index).filter(index => !usedSource.has(index)),
    targetOnly: target.features.map((_, index) => index).filter(index => !usedTarget.has(index)),
    ambiguousSource: [...ambiguous]
  };
}
