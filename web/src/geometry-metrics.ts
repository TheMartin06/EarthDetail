const EARTH_RADIUS_METERS = 6_371_008.8;

export interface GeometryMetrics {
  lengthMeters: number;
  areaSquareMeters: number;
  vertexCount: number;
}

type Position = GeoJSON.Position;

function radians(degrees: number): number {
  return degrees * Math.PI / 180;
}

function haversineDistance(a: Position, b: Position): number {
  const lat1 = radians(a[1]);
  const lat2 = radians(b[1]);
  const deltaLat = lat2 - lat1;
  const deltaLon = radians(b[0] - a[0]);
  const h = Math.sin(deltaLat / 2) ** 2 +
    Math.cos(lat1) * Math.cos(lat2) * Math.sin(deltaLon / 2) ** 2;
  return 2 * EARTH_RADIUS_METERS * Math.asin(Math.min(1, Math.sqrt(h)));
}

function ringLength(ring: Position[]): number {
  let total = 0;
  for (let i = 1; i < ring.length; i++) total += haversineDistance(ring[i - 1], ring[i]);
  return total;
}

function sphericalRingArea(ring: Position[]): number {
  if (ring.length < 4) return 0;
  let sum = 0;
  for (let i = 0; i < ring.length - 1; i++) {
    const current = ring[i];
    const next = ring[i + 1];
    sum += radians(next[0] - current[0]) *
      (2 + Math.sin(radians(current[1])) + Math.sin(radians(next[1])));
  }
  return Math.abs(sum * EARTH_RADIUS_METERS * EARTH_RADIUS_METERS / 2);
}

function lineMetrics(positions: Position[]): GeometryMetrics {
  return {
    lengthMeters: ringLength(positions),
    areaSquareMeters: 0,
    vertexCount: positions.length
  };
}

function add(a: GeometryMetrics, b: GeometryMetrics): GeometryMetrics {
  return {
    lengthMeters: a.lengthMeters + b.lengthMeters,
    areaSquareMeters: a.areaSquareMeters + b.areaSquareMeters,
    vertexCount: a.vertexCount + b.vertexCount
  };
}

const EMPTY: GeometryMetrics = { lengthMeters: 0, areaSquareMeters: 0, vertexCount: 0 };

export function measureGeometry(geometry: GeoJSON.Geometry | null): GeometryMetrics {
  if (!geometry) return { ...EMPTY };
  switch (geometry.type) {
    case "Point":
      return { ...EMPTY, vertexCount: 1 };
    case "MultiPoint":
      return { ...EMPTY, vertexCount: geometry.coordinates.length };
    case "LineString":
      return lineMetrics(geometry.coordinates);
    case "MultiLineString":
      return geometry.coordinates.reduce((total, line) => add(total, lineMetrics(line)), { ...EMPTY });
    case "Polygon": {
      const [outer, ...holes] = geometry.coordinates;
      return {
        lengthMeters: geometry.coordinates.reduce((total, ring) => total + ringLength(ring), 0),
        areaSquareMeters: Math.max(0, sphericalRingArea(outer ?? []) -
          holes.reduce((total, ring) => total + sphericalRingArea(ring), 0)),
        vertexCount: geometry.coordinates.reduce((total, ring) => total + ring.length, 0)
      };
    }
    case "MultiPolygon":
      return geometry.coordinates.reduce((total, polygon) => add(total, measureGeometry({
        type: "Polygon", coordinates: polygon
      })), { ...EMPTY });
    case "GeometryCollection":
      return geometry.geometries.reduce((total, child) => add(total, measureGeometry(child)), { ...EMPTY });
  }
}
