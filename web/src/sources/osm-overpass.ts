import { sha256Hex } from "../core/hash";
import { validateWgs84Bounds, type ProvenanceMetadata, type Wgs84Bounds } from "../core/types";

export const DEFAULT_OVERPASS_ENDPOINT = "https://overpass-api.de/api/interpreter";
export const MAX_OVERPASS_BBOX_DEG2 = 0.05;
export const MAX_OVERPASS_BYTES = 20 * 1024 * 1024;

export interface OverpassElement {
  type: "node" | "way" | "relation";
  id: number;
  lat?: number;
  lon?: number;
  nodes?: number[];
  geometry?: Array<{ lat: number; lon: number }>;
  members?: Array<{
    type: string;
    ref: number;
    role?: string;
    geometry?: Array<{ lat: number; lon: number }>;
  }>;
  tags?: Record<string, string>;
}

export interface OverpassResponse {
  osm3s?: { timestamp_osm_base?: string };
  remark?: string;
  elements: OverpassElement[];
}

export interface OsmAcquisitionResult {
  rawJson: string;
  rawSha256: string;
  geojson: GeoJSON.FeatureCollection;
  osmBaseTimestamp: string | null;
  remarkWarning: string | null;
  counts: {
    elements: number;
    buildings: number;
    roads: number;
    paths: number;
    water: number;
  };
  provenance: ProvenanceMetadata;
}

export function buildOverpassQuery(bounds: Wgs84Bounds): string {
  const [west, south, east, north] = validateWgs84Bounds(bounds);
  const areaDeg2 = (east - west) * (north - south);
  if (areaDeg2 > MAX_OVERPASS_BBOX_DEG2) {
    throw new Error(
      `El área (${areaDeg2.toFixed(4)} deg²) supera el límite seguro de Overpass (${MAX_OVERPASS_BBOX_DEG2} deg²).`
    );
  }
  const bbox = `${south},${west},${north},${east}`;
  return [
    "[out:json][timeout:25];",
    "(",
    `nwr[building](${bbox});`,
    `way[highway](${bbox});`,
    `nwr[waterway](${bbox});`,
    `nwr[natural=water](${bbox});`,
    ");",
    "out body geom;"
  ].join("");
}

function isAreaTags(tags: Record<string, string>): boolean {
  if (tags.area === "yes") return true;
  if (tags.building && tags.building !== "no") return true;
  if (tags.natural === "water" || tags.landuse || tags.leisure || tags.amenity) return true;
  return false;
}

function coordsFromGeometry(points?: Array<{ lat: number; lon: number }>): [number, number][] {
  if (!Array.isArray(points)) return [];
  const result: [number, number][] = [];
  for (const pt of points) {
    if (
      pt &&
      typeof pt.lon === "number" &&
      typeof pt.lat === "number" &&
      Number.isFinite(pt.lon) &&
      Number.isFinite(pt.lat) &&
      pt.lon >= -180 &&
      pt.lon <= 180 &&
      pt.lat >= -90 &&
      pt.lat <= 90
    ) {
      result.push([pt.lon, pt.lat]);
    }
  }
  return result;
}

/**
 * Deterministically converts a raw Overpass JSON payload into an RFC 7946
 * WGS84 GeoJSON FeatureCollection while preserving OSM IDs and tags.
 */
export function overpassToGeoJSON(payload: OverpassResponse): GeoJSON.FeatureCollection {
  if (!payload || !Array.isArray(payload.elements)) {
    throw new Error("La respuesta Overpass no contiene un array 'elements'.");
  }

  const nodes = new Map<number, [number, number]>();
  for (const el of payload.elements) {
    if (
      el.type === "node" &&
      typeof el.id === "number" &&
      typeof el.lon === "number" &&
      typeof el.lat === "number" &&
      Number.isFinite(el.lon) &&
      Number.isFinite(el.lat)
    ) {
      nodes.set(el.id, [el.lon, el.lat]);
    }
  }

  const features: GeoJSON.Feature[] = [];
  for (const el of payload.elements) {
    const tags = el.tags ?? {};
    const baseProps: Record<string, unknown> = {
      ...tags,
      _osm_type: el.type,
      _osm_id: el.id
    };

    if (el.type === "node") {
      if (!Object.keys(tags).length) continue;
      const coord = nodes.get(el.id);
      if (!coord) continue;
      features.push({
        type: "Feature",
        id: `node/${el.id}`,
        properties: baseProps,
        geometry: { type: "Point", coordinates: coord }
      });
    } else if (el.type === "way") {
      let coords = coordsFromGeometry(el.geometry);
      if (!coords.length && Array.isArray(el.nodes)) {
        coords = el.nodes
          .map(nodeId => nodes.get(nodeId))
          .filter((pt): pt is [number, number] => Boolean(pt));
      }
      if (coords.length < 2) continue;
      const closed =
        coords.length >= 4 &&
        coords[0][0] === coords[coords.length - 1][0] &&
        coords[0][1] === coords[coords.length - 1][1];
      const geometry: GeoJSON.Geometry = closed && isAreaTags(tags)
        ? { type: "Polygon", coordinates: [coords] }
        : { type: "LineString", coordinates: coords };
      features.push({
        type: "Feature",
        id: `way/${el.id}`,
        properties: baseProps,
        geometry
      });
    } else if (el.type === "relation" && Array.isArray(el.members)) {
      const rings: [number, number][][] = [];
      const lines: [number, number][][] = [];
      for (const member of el.members) {
        const coords = coordsFromGeometry(member.geometry);
        if (coords.length < 2) continue;
        const closed =
          coords.length >= 4 &&
          coords[0][0] === coords[coords.length - 1][0] &&
          coords[0][1] === coords[coords.length - 1][1];
        if (closed && (member.role === "outer" || member.role === "inner" || isAreaTags(tags))) {
          rings.push(coords);
        } else {
          lines.push(coords);
        }
      }
      if (rings.length) {
        features.push({
          type: "Feature",
          id: `relation/${el.id}`,
          properties: baseProps,
          geometry: { type: "Polygon", coordinates: rings }
        });
      } else if (lines.length) {
        features.push({
          type: "Feature",
          id: `relation/${el.id}`,
          properties: baseProps,
          geometry: { type: "MultiLineString", coordinates: lines }
        });
      }
    }
  }

  return { type: "FeatureCollection", features };
}

export async function queryOverpassOsm(
  bounds: Wgs84Bounds,
  options: {
    endpoint?: string;
    fetchImpl?: typeof fetch;
    signal?: AbortSignal;
  } = {}
): Promise<OsmAcquisitionResult> {
  const endpoint = options.endpoint ?? DEFAULT_OVERPASS_ENDPOINT;
  if (!endpoint.startsWith("https://") || endpoint.includes("?") || endpoint.includes("#")) {
    throw new Error("El endpoint de Overpass debe ser una URL HTTPS limpia.");
  }
  const query = buildOverpassQuery(bounds);
  const fetchImpl = options.fetchImpl ?? fetch;

  const response = await fetchImpl(endpoint, {
    method: "POST",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8",
      Accept: "application/json"
    },
    body: new URLSearchParams({ data: query }).toString(),
    signal: options.signal
  });

  if (!response.ok) {
    if (response.status === 429) {
      throw new Error("Overpass ha limitado temporalmente las consultas (HTTP 429). Espera unos minutos antes de reintentar.");
    }
    if (response.status === 502 || response.status === 503 || response.status === 504) {
      throw new Error(`Overpass no está disponible temporalmente (HTTP ${response.status}). No repitas en bucle.`);
    }
    throw new Error(`Overpass devolvió HTTP ${response.status}.`);
  }

  const rawJson = await response.text();
  const byteLength = new TextEncoder().encode(rawJson).byteLength;
  if (byteLength > MAX_OVERPASS_BYTES) {
    throw new Error("La respuesta de Overpass supera el límite seguro de 20 MiB.");
  }

  let parsed: OverpassResponse;
  try {
    parsed = JSON.parse(rawJson) as OverpassResponse;
  } catch {
    throw new Error("Overpass devolvió un JSON no interpretable.");
  }

  const geojson = overpassToGeoJSON(parsed);
  const rawSha256 = await sha256Hex(rawJson);
  const remarkWarning = typeof parsed.remark === "string" && parsed.remark.trim()
    ? parsed.remark.trim()
    : null;

  const pathTypes = new Set(["footway", "path", "track", "cycleway", "steps"]);
  let buildings = 0;
  let roads = 0;
  let paths = 0;
  let water = 0;
  for (const el of parsed.elements) {
    const tags = el.tags ?? {};
    if (tags.building && tags.building !== "no" && tags.building !== "false") buildings++;
    if (tags.highway) {
      if (pathTypes.has(tags.highway)) paths++;
      else roads++;
    }
    if (tags.waterway || tags.natural === "water") water++;
  }

  const provenance: ProvenanceMetadata = {
    provider: "OpenStreetMap contributors",
    product: "Overpass API read-only zone snapshot (converted to WGS84 GeoJSON)",
    sourceUrl: endpoint,
    licence: "ODbL 1.0",
    attribution: "© OpenStreetMap contributors",
    acquiredAt: new Date().toISOString(),
    sourceCrs: "EPSG:4326",
    sha256: rawSha256,
    evidenceClass: "observed",
    quality: {
      spatialResolution: "Vector colaborativo (precisión heterogénea según fuente de mapeo)",
      positionalAccuracy: "Variable por contribuidor y ortofoto de origen (típicamente 1–5 m)",
      limitations: [
        "Consulta de solo lectura; EarthDetail nunca sube cambios automáticos a OSM.",
        "La presencia o ausencia de elementos en OSM no demuestra completitud real.",
        ...(remarkWarning ? [`Aviso de servidor Overpass (posible truncamiento): ${remarkWarning}`] : [])
      ]
    },
    processing: [
      `Consulta acotada Overpass sobre bbox WGS84: ${bounds.join(",")}`,
      "Respuesta JSON original conservada con SHA-256",
      `Convertidas ${geojson.features.length} entidades a GeoJSON RFC 7946`
    ]
  };

  return {
    rawJson,
    rawSha256,
    geojson,
    osmBaseTimestamp: parsed.osm3s?.timestamp_osm_base ?? null,
    remarkWarning,
    counts: {
      elements: parsed.elements.length,
      buildings,
      roads,
      paths,
      water
    },
    provenance
  };
}
