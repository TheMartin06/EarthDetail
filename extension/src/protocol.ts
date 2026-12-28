import type {
  ExtensionProposalTransferMessage,
  GeoJSONFeature,
  GeoJSONGeometry,
  ProposalSummary
} from "./types";

export const BRIDGE_CHANNEL = "earthdetail-extension-bridge";
export const BRIDGE_PROTOCOL_VERSION = "1.0.0";
export const MAX_TRANSFER_FEATURES = 5000;
export const STORAGE_BATCH_KEY = "earthdetail_approved_batch_v1";

const ALLOWED_LOCAL_HOSTS = new Set(["localhost", "127.0.0.1"]);

/**
 * Validates that a bridge message comes from an explicitly permitted EarthDetail origin.
 * Allows local development servers by default and optional HTTPS origins configured explicitly.
 */
export function isAllowedEarthDetailOrigin(origin: string, extraHttpsOrigins: string[] = []): boolean {
  try {
    const parsed = new URL(origin);
    if (parsed.protocol === "http:" && ALLOWED_LOCAL_HOSTS.has(parsed.hostname)) {
      return true;
    }
    if (parsed.protocol === "https:") {
      return extraHttpsOrigins.some(allowed => {
        try {
          return new URL(allowed).origin === parsed.origin;
        } catch {
          return false;
        }
      });
    }
    return false;
  } catch {
    return false;
  }
}

function isFiniteCoordinatePair(value: unknown): value is [number, number] {
  return (
    Array.isArray(value) &&
    value.length >= 2 &&
    typeof value[0] === "number" &&
    typeof value[1] === "number" &&
    Number.isFinite(value[0]) &&
    Number.isFinite(value[1]) &&
    value[0] >= -180 &&
    value[0] <= 180 &&
    value[1] >= -90 &&
    value[1] <= 90
  );
}

function extractPositions(geometry: GeoJSONGeometry | null, out: [number, number][], depth = 0): void {
  if (!geometry || depth > 24) return;
  if (geometry.type === "GeometryCollection" && Array.isArray(geometry.geometries)) {
    for (const child of geometry.geometries) extractPositions(child, out, depth + 1);
    return;
  }
  const walk = (node: unknown, level: number): void => {
    if (!Array.isArray(node) || level > 24) return;
    if (typeof node[0] === "number") {
      if (isFiniteCoordinatePair(node)) out.push([node[0], node[1]]);
      return;
    }
    for (const child of node) walk(child, level + 1);
  };
  walk(geometry.coordinates, 0);
}

export function computeFeatureCentroid(feature: GeoJSONFeature): [number, number] | null {
  const positions: [number, number][] = [];
  extractPositions(feature.geometry, positions);
  if (positions.length === 0) return null;
  let sumLon = 0;
  let sumLat = 0;
  for (const [lon, lat] of positions) {
    sumLon += lon;
    sumLat += lat;
  }
  return [sumLon / positions.length, sumLat / positions.length];
}

function getEarthDetailMeta(properties: Record<string, unknown> | null): Record<string, unknown> | null {
  if (!properties || typeof properties !== "object") return null;
  const meta = properties._earthdetail;
  if (!meta || typeof meta !== "object") return null;
  return meta as Record<string, unknown>;
}

function isApprovedProposalFeature(value: unknown): value is GeoJSONFeature {
  if (!value || typeof value !== "object") return false;
  const feature = value as Partial<GeoJSONFeature>;
  if (feature.type !== "Feature") return false;
  if (!feature.geometry || typeof feature.geometry !== "object") return false;
  if (!feature.properties || typeof feature.properties !== "object") return false;
  const meta = getEarthDetailMeta(feature.properties as Record<string, unknown>);
  if (!meta) return false;
  // Enforce human-review gate matching web/src/core/review-queue.ts
  if (meta.review_status !== "accepted") return false;
  if (meta.osm_upload_policy !== "human_review_required_never_auto_uploaded") return false;
  return computeFeatureCentroid(feature as GeoJSONFeature) !== null;
}

/**
 * Strictly validates incoming EarthDetail bridge payloads.
 * Rejects any message where autoUploadAllowed !== false or containing unreviewed proposals.
 */
export function isValidTransferMessage(value: unknown): value is ExtensionProposalTransferMessage {
  if (!value || typeof value !== "object") return false;
  const msg = value as Partial<ExtensionProposalTransferMessage>;
  if (msg.channel !== BRIDGE_CHANNEL) return false;
  if (msg.version !== BRIDGE_PROTOCOL_VERSION) return false;
  if (msg.type !== "TRANSFER_APPROVED_PROPOSALS") return false;

  const payload = msg.payload;
  if (!payload || typeof payload !== "object") return false;
  if (payload.autoUploadAllowed !== false) return false;
  if (typeof payload.projectId !== "string" || !payload.projectId.trim()) return false;
  if (typeof payload.zoneId !== "string" || !payload.zoneId.trim()) return false;
  if (typeof payload.exportedAt !== "string" || !payload.exportedAt.trim()) return false;
  if (!payload.featureCollection || payload.featureCollection.type !== "FeatureCollection") return false;
  if (!Array.isArray(payload.featureCollection.features)) return false;
  if (payload.featureCollection.features.length > MAX_TRANSFER_FEATURES) return false;
  if (payload.approvedCount !== payload.featureCollection.features.length) return false;

  for (const feature of payload.featureCollection.features) {
    if (!isApprovedProposalFeature(feature)) return false;
  }
  return true;
}

function safeString(value: unknown, fallback: string, maxLength = 140): string {
  if (typeof value !== "string") return fallback;
  const trimmed = value.trim();
  if (!trimmed) return fallback;
  return trimmed.length > maxLength ? `${trimmed.slice(0, maxLength - 1)}…` : trimmed;
}

export function summarizeProposalFeature(feature: GeoJSONFeature, index: number): ProposalSummary {
  const props = (feature.properties ?? {}) as Record<string, unknown>;
  const meta = getEarthDetailMeta(props) ?? {};
  const prov = (meta.provenance && typeof meta.provenance === "object"
    ? (meta.provenance as Record<string, unknown>)
    : {});

  const id = safeString(meta.candidate_id ?? feature.id, `proposal-${index + 1}`, 80);
  const title = safeString(props.name ?? props.building ?? props.highway ?? meta.source, `Propuesta #${index + 1}`);
  const category = safeString(props.building ? "building" : props.highway ? "highway" : props.class ?? props.currentUse, "elemento");
  const source = safeString(prov.provider ?? meta.source, "Fuente no especificada");
  const license = safeString(prov.license, "Revisar licencia");
  const rawConfidence = meta.confidence;
  const confidence =
    typeof rawConfidence === "number" && Number.isFinite(rawConfidence)
      ? `${Math.round(Math.max(0, Math.min(1, rawConfidence)) * 100)}%`
      : safeString(rawConfidence, "revisar", 24);

  return {
    id,
    title,
    category,
    source,
    license,
    confidence,
    centroid: computeFeatureCentroid(feature),
    feature
  };
}
