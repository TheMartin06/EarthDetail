export type Wgs84Bounds = [number, number, number, number]; // [west, south, east, north]

export type EvidenceClass = "observed" | "detected" | "inferred";

export interface GeographicQualityMetadata {
  spatialResolution?: string;
  positionalAccuracy?: string;
  geometricPrecision?: string;
  reconstructionQuality?: string;
  detectionUncertainty?: number;
  limitations: string[];
}

export interface AIExecutionTrace {
  provider: string;
  model: string;
  version: string;
  executedAt: string;
  confidence: number;
  estimatedCostUsd?: number;
}

export interface ProvenanceMetadata {
  provider: string;
  product: string;
  sourceUrl?: string;
  licence: string;
  attribution: string;
  acquiredAt: string;
  sourceCrs: string;
  sha256?: string;
  evidenceClass: EvidenceClass;
  quality: GeographicQualityMetadata;
  processing: string[];
  aiTrace?: AIExecutionTrace;
}

export type ZoneStatus = "planned" | "acquired" | "analysed" | "reviewed" | "exported";

export interface ZoneRecord {
  zoneId: string;
  name: string;
  bounds: Wgs84Bounds;
  status: ZoneStatus;
  notes: string;
  updatedAt: string;
}

export interface WorkspaceProject {
  id: string;
  name: string;
  description: string;
  activeZoneId: string;
  zones: ZoneRecord[];
  createdAt: number;
  updatedAt: number;
}

export type LayerSourceType =
  | "synthetic"
  | "geojson"
  | "osm-overpass"
  | "catastro-wfs"
  | "overture"
  | "pnoa-wms"
  | "comparison-discrepancy"
  | "ai-detection"
  | "photogrammetry-cameras";

export interface WmsLayerConfig {
  endpoint: string;
  layers: string;
  format: string;
  transparent: boolean;
  version: string;
  attribution: string;
}

export interface WorkspaceLayer {
  id: string;
  projectId: string;
  zoneId?: string;
  name: string;
  sourceType: LayerSourceType;
  visible: boolean;
  opacity: number;
  order: number;
  color: string;
  isSynthetic: boolean;
  featureCount: number;
  bounds?: Wgs84Bounds;
  rawAssetKey?: string;
  provenance: ProvenanceMetadata;
  data?: GeoJSON.FeatureCollection;
  wmsConfig?: WmsLayerConfig;
  createdAt: number;
  updatedAt: number;
}

export type ReviewStatus = "proposed" | "accepted" | "rejected";

export interface ReviewEvent {
  status: ReviewStatus;
  at: string;
  note: string;
}

export interface ReviewCandidate {
  candidateId: string;
  projectId: string;
  zoneId: string;
  sourceLayerId: string;
  sourceLabel: string;
  status: ReviewStatus;
  feature: GeoJSON.Feature;
  provenance: ProvenanceMetadata;
  confidence?: number;
  createdAt: string;
  updatedAt: string;
  history: ReviewEvent[];
}

export interface PhotoExifMetadata {
  make?: string;
  model?: string;
  dateTimeOriginal?: string;
  focalLengthMm?: number;
  focalLength35mm?: number;
  imageWidth?: number;
  imageHeight?: number;
  orientation?: number;
  gpsLatitude?: number;
  gpsLongitude?: number;
  gpsAltitudeMeters?: number;
}

export interface PhotoAssetRecord {
  id: string;
  projectId: string;
  zoneId?: string;
  filename: string;
  mimeType: string;
  sizeBytes: number;
  sha256: string;
  opfsKey?: string;
  exif: PhotoExifMetadata;
  hasGps: boolean;
  estimatedGroundFootprintMeters?: [number, number];
  warnings: string[];
  importedAt: string;
}

export function validateSafeIdentifier(value: string, label: string): string {
  const trimmed = value.trim();
  if (!trimmed || trimmed.length > 80 || /[/\\]|\.\./.test(trimmed)) {
    throw new Error(`${label} debe ser un identificador seguro sin separadores de ruta.`);
  }
  return trimmed;
}

export function validateWgs84Bounds(bounds: Wgs84Bounds): Wgs84Bounds {
  if (!Array.isArray(bounds) || bounds.length !== 4) {
    throw new Error("Los límites WGS84 deben contener [west, south, east, north].");
  }
  const [west, south, east, north] = bounds;
  if (!bounds.every(value => typeof value === "number" && Number.isFinite(value))) {
    throw new Error("Las coordenadas de los límites deben ser números finitos.");
  }
  if (west < -180 || east > 180 || south < -90 || north > 90) {
    throw new Error("Los límites están fuera del rango WGS84 válido.");
  }
  if (west >= east || south >= north) {
    throw new Error("Los límites deben tener ancho y alto positivos (sin cruce de antimeridiano).");
  }
  return [west, south, east, north];
}

export function createDefaultAzabalProject(now = Date.now()): WorkspaceProject {
  const iso = new Date(now).toISOString();
  return {
    id: "azabal-pilot",
    name: "Azabal",
    description: "Zona piloto inicial · Casar de Palomero (Cáceres, Extremadura)",
    activeZoneId: "azabal-core",
    zones: [
      {
        zoneId: "azabal-core",
        name: "Azabal núcleo",
        bounds: [-6.306, 40.294, -6.294, 40.301],
        status: "planned",
        notes: "Área piloto inicial de validación multi-fuente en WGS84 (EPSG:4326).",
        updatedAt: iso
      }
    ],
    createdAt: now,
    updatedAt: now
  };
}
