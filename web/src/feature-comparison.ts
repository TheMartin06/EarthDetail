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
interface Summary { bounds: Bounds; centroid: [number, number]; area: number }
interface MeterBounds { minX: number; minY: number; maxX: number; maxY: number }
interface IndexedSummary { index: number; summary: Summary; bounds: MeterBounds }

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

function toMeterBounds(bounds: Bounds, referenceLatitude: number): MeterBounds {
  const [minX, minY] = localXY([bounds.minX, bounds.minY], referenceLatitude);
  const [maxX, maxY] = localXY([bounds.maxX, bounds.maxY], referenceLatitude);
  return { minX, minY, maxX, maxY };
}

function boundsOverlap(a: MeterBounds, b: MeterBounds): number {
  const intersection = Math.max(0, Math.min(a.maxX, b.maxX) - Math.max(a.minX, b.minX)) *
    Math.max(0, Math.min(a.maxY, b.maxY) - Math.max(a.minY, b.minY));
  const areaA = Math.max(0, a.maxX - a.minX) * Math.max(0, a.maxY - a.minY);
  const areaB = Math.max(0, b.maxX - b.minX) * Math.max(0, b.maxY - b.minY);
  const union = areaA + areaB - intersection;
  return union > 0 ? intersection / union : 0;
}

function centroidDistance(a: [number, number], b: [number, number], referenceLatitude: number): number {
  const left = localXY(a, referenceLatitude);
  const right = localXY(b, referenceLatitude);
  return Math.hypot(left[0] - right[0], left[1] - right[1]);
}

function lowerBoundByMinX(items: IndexedSummary[], value: number): number {
  let low = 0;
  let high = items.length;
  while (low < high) {
    const middle = (low + high) >>> 1;
    if (items[middle].bounds.minX < value) low = middle + 1;
    else high = middle;
  }
  return low;
}

export function compareFeatureCollections(
  source: GeoJSON.FeatureCollection,
  target: GeoJSON.FeatureCollection,
  options: ComparisonOptions = {}
): FeatureComparison {
  const minOverlap = options.minimumBoundsOverlap ?? 0.35;
  const maxDistance = options.maximumCentroidDistanceMeters ?? 12;
  const minAreaRatio = options.minimumAreaRatio ?? 0.35;
  if (!Number.isFinite(minOverlap) || minOverlap < 0 || minOverlap > 1 ||
      !Number.isFinite(maxDistance) || maxDistance < 0 ||
      !Number.isFinite(minAreaRatio) || minAreaRatio < 0 || minAreaRatio > 1) {
    throw new Error("Los umbrales de comparación no son válidos.");
  }

  const sourceSummaries = source.features.map(summarize);
  const targetSummaries = target.features.map(summarize);
  const candidates: Array<FeatureMatch & { score: number }> = [];
  const allLatitudes = [...sourceSummaries, ...targetSummaries]
    .filter((item): item is Summary => item !== null)
    .flatMap(item => [item.bounds.minY, item.bounds.maxY]);
  const referenceLatitude = allLatitudes.length
    ? allLatitudes.reduce((sum, latitude) => sum + latitude, 0) / allLatitudes.length
    : 0;

  const indexedTargets: IndexedSummary[] = targetSummaries.flatMap((summary, index) => summary
    ? [{ index, summary, bounds: toMeterBounds(summary.bounds, referenceLatitude) }]
    : []).sort((left, right) => left.bounds.minX - right.bounds.minX);
  const sourceBounds = sourceSummaries.map(summary =>
    summary ? toMeterBounds(summary.bounds, referenceLatitude) : null
  );
  const targetBounds = new Map(indexedTargets.map(item => [item.index, item.bounds]));

  sourceSummaries.forEach((left, sourceIndex) => {
    if (!left) return;
    const leftBounds = sourceBounds[sourceIndex]!;
    const start = lowerBoundByMinX(indexedTargets, leftBounds.minX - maxDistance);
    for (let cursor = start; cursor < indexedTargets.length; cursor++) {
      const indexed = indexedTargets[cursor];
      if (indexed.bounds.minX > leftBounds.maxX + maxDistance) break;
      const right = indexed.summary;
      if (indexed.bounds.maxX < leftBounds.minX - maxDistance ||
          indexed.bounds.minY > leftBounds.maxY + maxDistance ||
          indexed.bounds.maxY < leftBounds.minY - maxDistance) continue;

      const overlap = boundsOverlap(leftBounds, indexed.bounds);
      const distance = centroidDistance(left.centroid, right.centroid, referenceLatitude);
      const ratio = Math.min(left.area, right.area) / Math.max(left.area, right.area, 1);
      const plausible = overlap >= minOverlap || (distance <= maxDistance && ratio >= minAreaRatio);
      if (!plausible) continue;
      const score = overlap * 0.65 +
        Math.max(0, 1 - distance / Math.max(maxDistance, 1)) * 0.25 + ratio * 0.1;
      candidates.push({
        sourceIndex, targetIndex: indexed.index, boundsOverlap: overlap,
        centroidDistanceMeters: distance, areaRatio: ratio,
        confidence: overlap >= 0.75 && distance <= maxDistance / 2 && ratio >= 0.75 ? "high" : "review",
        score
      });
    }
  });

  candidates.sort((x, y) => y.score - x.score);
  const usedSource = new Set<number>();
  const usedTarget = new Set<number>();
  const matches: FeatureMatch[] = [];
  const ambiguous = new Set<number>();
  const candidatesBySource = new Map<number, Array<FeatureMatch & { score: number }>>();
  for (const candidate of candidates) {
    const group = candidatesBySource.get(candidate.sourceIndex) ?? [];
    group.push(candidate);
    candidatesBySource.set(candidate.sourceIndex, group);
  }
  for (const candidate of candidates) {
    if (usedSource.has(candidate.sourceIndex) || usedTarget.has(candidate.targetIndex)) continue;
    const alternatives = candidatesBySource.get(candidate.sourceIndex) ?? [];
    if (alternatives.some(other => other.targetIndex !== candidate.targetIndex &&
        Math.abs(candidate.score - other.score) < 0.08)) ambiguous.add(candidate.sourceIndex);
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
