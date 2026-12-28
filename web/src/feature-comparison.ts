import { normalizeSemanticCategory, type SemanticCategory } from "./core/semantic-normalize";
import { EARTH_RADIUS_METERS, measureGeometry, toRadians } from "./geometry-metrics";
import { computeExactPolygonIoU } from "./polygon-iou";

export interface ComparisonOptions {
  minimumBoundsOverlap?: number;
  maximumCentroidDistanceMeters?: number;
  minimumAreaRatio?: number;
  requireSameSemanticCategory?: boolean;
  useExactPolygonIoU?: boolean;
}

export interface FeatureMatch {
  sourceIndex: number;
  targetIndex: number;
  boundsOverlap: number;
  polygonIoU?: number;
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

type GeometryDimension = 0 | 1 | 2;
interface Bounds { minX: number; minY: number; maxX: number; maxY: number }
interface Summary {
  bounds: Bounds;
  centroid: [number, number];
  area: number;
  length: number;
  dimension: GeometryDimension;
  semanticCategory: SemanticCategory;
}
interface MeterBounds { minX: number; minY: number; maxX: number; maxY: number }
interface IndexedSummary { index: number; summary: Summary; bounds: MeterBounds }

const MAX_GEOMETRY_DEPTH = 32;

function geometryDimension(geometry: GeoJSON.Geometry | null, depth = 0): GeometryDimension {
  if (!geometry || depth > MAX_GEOMETRY_DEPTH) return 0;
  switch (geometry.type) {
    case "Point":
    case "MultiPoint":
      return 0;
    case "LineString":
    case "MultiLineString":
      return 1;
    case "Polygon":
    case "MultiPolygon":
      return 2;
    case "GeometryCollection": {
      let maxDim: GeometryDimension = 0;
      for (const child of geometry.geometries) {
        const childDim = geometryDimension(child, depth + 1);
        if (childDim > maxDim) maxDim = childDim;
      }
      return maxDim;
    }
    default:
      return 0;
  }
}

function visitUniqueVertices(
  geometry: GeoJSON.Geometry | null,
  visit: (position: GeoJSON.Position) => void,
  depth = 0
): void {
  if (!geometry || depth > MAX_GEOMETRY_DEPTH) return;
  if (geometry.type === "GeometryCollection") {
    for (const child of geometry.geometries) visitUniqueVertices(child, visit, depth + 1);
    return;
  }
  if (geometry.type === "Polygon") {
    for (const ring of geometry.coordinates) {
      const limit = ring.length > 1 && ring[0][0] === ring[ring.length - 1][0] && ring[0][1] === ring[ring.length - 1][1]
        ? ring.length - 1
        : ring.length;
      for (let i = 0; i < limit; i++) {
        const pos = ring[i];
        if (pos.length >= 2 && Number.isFinite(pos[0]) && Number.isFinite(pos[1])) visit(pos);
      }
    }
    return;
  }
  if (geometry.type === "MultiPolygon") {
    for (const polygon of geometry.coordinates) {
      visitUniqueVertices({ type: "Polygon", coordinates: polygon }, visit, depth + 1);
    }
    return;
  }
  const walk = (value: unknown, level: number): void => {
    if (!Array.isArray(value) || level > MAX_GEOMETRY_DEPTH) return;
    if (typeof value[0] === "number") {
      if (value.length >= 2 && Number.isFinite(value[0]) && Number.isFinite(value[1])) {
        visit(value as GeoJSON.Position);
      }
      return;
    }
    for (const item of value) walk(item, level + 1);
  };
  walk(geometry.coordinates, 0);
}

function summarize(feature: GeoJSON.Feature): Summary | null {
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  let sumX = 0, sumY = 0, count = 0;
  visitUniqueVertices(feature.geometry, ([x, y]) => {
    minX = Math.min(minX, x); minY = Math.min(minY, y);
    maxX = Math.max(maxX, x); maxY = Math.max(maxY, y);
    sumX += x; sumY += y; count++;
  });
  if (!count) return null;
  const metrics = measureGeometry(feature.geometry);
  return {
    bounds: { minX, minY, maxX, maxY },
    centroid: [sumX / count, sumY / count],
    area: metrics.areaSquareMeters,
    length: metrics.lengthMeters,
    dimension: geometryDimension(feature.geometry),
    semanticCategory: normalizeSemanticCategory(feature.properties)
  };
}

function localXY(position: [number, number], referenceLatitude: number): [number, number] {
  const cosLat = Math.max(1e-6, Math.cos(toRadians(referenceLatitude)));
  return [
    EARTH_RADIUS_METERS * toRadians(position[0]) * cosLat,
    EARTH_RADIUS_METERS * toRadians(position[1])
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
  const requireSameSemantic = options.requireSameSemanticCategory ?? false;
  const useExactPolygonIoU = options.useExactPolygonIoU ?? true;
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
  const maxTargetWidth = indexedTargets.reduce(
    (max, item) => Math.max(max, item.bounds.maxX - item.bounds.minX),
    0
  );
  const sourceBounds = sourceSummaries.map(summary =>
    summary ? toMeterBounds(summary.bounds, referenceLatitude) : null
  );

  sourceSummaries.forEach((left, sourceIndex) => {
    if (!left) return;
    const leftBounds = sourceBounds[sourceIndex]!;
    // Subtract maxTargetWidth so wide targets starting further west than
    // leftBounds.minX - maxDistance are never skipped by the minX binary search.
    const start = lowerBoundByMinX(indexedTargets, leftBounds.minX - maxDistance - maxTargetWidth);
    for (let cursor = start; cursor < indexedTargets.length; cursor++) {
      const indexed = indexedTargets[cursor];
      if (indexed.bounds.minX > leftBounds.maxX + maxDistance) break;
      const right = indexed.summary;
      if (indexed.bounds.maxX < leftBounds.minX - maxDistance ||
          indexed.bounds.minY > leftBounds.maxY + maxDistance ||
          indexed.bounds.maxY < leftBounds.minY - maxDistance) continue;

      if (
        requireSameSemantic &&
        left.semanticCategory !== "unclassified" &&
        right.semanticCategory !== "unclassified" &&
        left.semanticCategory !== right.semanticCategory
      ) {
        continue;
      }

      const distance = centroidDistance(left.centroid, right.centroid, referenceLatitude);
      const distanceScore = maxDistance > 0
        ? Math.max(0, 1 - distance / maxDistance)
        : (distance === 0 ? 1 : 0);

      let overlap = boundsOverlap(leftBounds, indexed.bounds);
      let polygonIoU: number | undefined;
      let ratio = 0;
      let plausible = false;
      let score = 0;
      let confidence: "high" | "review" = "review";

      if (left.dimension === 0 && right.dimension === 0) {
        // Point-to-point comparison: use direct centroid distance.
        overlap = distance === 0 ? 1 : 0;
        ratio = 1;
        plausible = distance <= maxDistance;
        score = distanceScore;
        confidence = distance <= maxDistance / 2 ? "high" : "review";
      } else if (left.dimension === 1 && right.dimension === 1) {
        // Line-to-line comparison: combine bounds overlap, centroid proximity and length ratio.
        const maxLength = Math.max(left.length, right.length);
        ratio = maxLength > 0 ? Math.min(left.length, right.length) / maxLength : 1;
        plausible = overlap >= minOverlap || (distance <= maxDistance && ratio >= minAreaRatio);
        score = overlap * 0.45 + distanceScore * 0.4 + ratio * 0.15;
        confidence = distance <= maxDistance / 2 && ratio >= 0.75 ? "high" : "review";
      } else if (left.dimension === 2 && right.dimension === 2) {
        // Polygon-to-polygon comparison with exact 2D IoU (concave & courtyard polygons).
        if (useExactPolygonIoU) {
          if (overlap === 0) {
            polygonIoU = 0;
          } else {
            const exact = computeExactPolygonIoU(
              source.features[sourceIndex].geometry,
              target.features[indexed.index].geometry,
              referenceLatitude
            );
            if (exact !== null) polygonIoU = exact;
          }
        }
        const effectiveOverlap = polygonIoU ?? overlap;
        const maxArea = Math.max(left.area, right.area);
        ratio = maxArea > 0 ? Math.min(left.area, right.area) / maxArea : 0;
        plausible = effectiveOverlap >= minOverlap || (distance <= maxDistance && ratio >= minAreaRatio);
        score = effectiveOverlap * 0.65 + distanceScore * 0.25 + ratio * 0.1;
        confidence = effectiveOverlap >= 0.75 && distance <= maxDistance / 2 && ratio >= 0.75 ? "high" : "review";
      } else {
        // Mixed-dimension features (e.g. Point vs Polygon) are not auto-matched.
        continue;
      }

      if (!plausible) continue;
      candidates.push({
        sourceIndex,
        targetIndex: indexed.index,
        boundsOverlap: overlap,
        ...(polygonIoU !== undefined ? { polygonIoU } : {}),
        centroidDistanceMeters: distance,
        areaRatio: ratio,
        confidence,
        score
      });
    }
  });

  candidates.sort((x, y) => y.score - x.score || x.sourceIndex - y.sourceIndex || x.targetIndex - y.targetIndex);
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
        Math.abs(candidate.score - other.score) < 0.08)) {
      ambiguous.add(candidate.sourceIndex);
    }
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
