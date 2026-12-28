import type { ViewportCoordinates } from "../types";

/**
 * Read-only adapter contract for external map editors (OpenStreetMap iD, Rapid).
 * Adapters NEVER submit changesets, mutate OSM data, or trigger automated saves.
 */
export interface EditorHostAdapter {
  readonly id: "osm-id" | "rapid";
  readonly displayName: string;
  readonly readOnly: true;
  matchesUrl(url: URL): boolean;
  parseViewport(url: URL): ViewportCoordinates | null;
  buildCenterHash(currentUrl: URL, lat: number, lon: number, zoom?: number): string;
}

/**
 * Parses standard `#map=zoom/lat/lon` fragments (including key=value hashes like `#background=Bing&map=18/40.3/-6.3`).
 */
export function parseMapHashFragment(hash: string): ViewportCoordinates | null {
  const cleaned = hash.startsWith("#") ? hash.slice(1) : hash;
  if (!cleaned) return null;

  const segments = cleaned.split("&");
  for (const segment of segments) {
    const [rawKey, rawValue] = segment.split("=");
    if (rawKey !== "map" || !rawValue) continue;
    const parts = rawValue.split("/").map(Number);
    if (parts.length < 3) continue;
    const [zoom, lat, lon] = parts;
    if (
      Number.isFinite(zoom) &&
      Number.isFinite(lat) &&
      Number.isFinite(lon) &&
      zoom >= 1 &&
      zoom <= 24 &&
      lat >= -90 &&
      lat <= 90 &&
      lon >= -180 &&
      lon <= 180
    ) {
      return { zoom, lat, lon };
    }
  }
  return null;
}

/**
 * Updates or inserts `map=zoom/lat/lon` inside the URL hash while preserving other editor parameters.
 */
export function replaceMapHashFragment(hash: string, lat: number, lon: number, zoom = 19): string {
  const safeZoom = Math.max(1, Math.min(22, Math.round(zoom)));
  const safeLat = Math.max(-90, Math.min(90, lat)).toFixed(6);
  const safeLon = Math.max(-180, Math.min(180, lon)).toFixed(6);
  const mapParam = `map=${safeZoom}/${safeLat}/${safeLon}`;

  const cleaned = hash.startsWith("#") ? hash.slice(1) : hash;
  if (!cleaned) return `#${mapParam}`;

  const segments = cleaned.split("&").filter(Boolean);
  let replaced = false;
  const updated = segments.map(segment => {
    if (segment.startsWith("map=")) {
      replaced = true;
      return mapParam;
    }
    return segment;
  });
  if (!replaced) updated.push(mapParam);
  return `#${updated.join("&")}`;
}
