export interface GeoJSONPosition extends Array<number> {
  0: number;
  1: number;
}

export interface GeoJSONGeometry {
  type: "Point" | "MultiPoint" | "LineString" | "MultiLineString" | "Polygon" | "MultiPolygon" | "GeometryCollection";
  coordinates?: unknown;
  geometries?: GeoJSONGeometry[];
}

export interface GeoJSONFeature {
  type: "Feature";
  id?: string | number;
  geometry: GeoJSONGeometry | null;
  properties: Record<string, unknown> | null;
}

export interface GeoJSONFeatureCollection {
  type: "FeatureCollection";
  features: GeoJSONFeature[];
}

export interface ExtensionProposalTransferMessage {
  channel: "earthdetail-extension-bridge";
  version: "1.0.0";
  type: "TRANSFER_APPROVED_PROPOSALS";
  payload: {
    projectId: string;
    zoneId: string;
    exportedAt: string;
    approvedCount: number;
    featureCollection: GeoJSONFeatureCollection;
    autoUploadAllowed: false;
  };
}

export interface StoredProposalBatch {
  projectId: string;
  zoneId: string;
  exportedAt: string;
  receivedAt: string;
  origin: string;
  approvedCount: number;
  autoUploadAllowed: false;
  featureCollection: GeoJSONFeatureCollection;
  inspectedIds: string[];
}

export interface ProposalSummary {
  id: string;
  title: string;
  category: string;
  source: string;
  license: string;
  confidence: string;
  centroid: [number, number] | null; // [lon, lat]
  feature: GeoJSONFeature;
}

export interface ViewportCoordinates {
  zoom: number;
  lat: number;
  lon: number;
}

export type RuntimeRequest =
  | { kind: "STORE_PROPOSAL_BATCH"; origin: string; message: ExtensionProposalTransferMessage }
  | { kind: "GET_PROPOSAL_BATCH" }
  | { kind: "CLEAR_PROPOSAL_BATCH" }
  | { kind: "TOGGLE_INSPECTED"; proposalId: string };

export interface RuntimeResponse {
  ok: boolean;
  error?: string;
  batch?: StoredProposalBatch | null;
}

export interface ChromeRuntimeLike {
  sendMessage: (message: unknown, callback?: (response: RuntimeResponse) => void) => void;
  onMessage: {
    addListener: (
      handler: (
        message: unknown,
        sender: { origin?: string; url?: string },
        sendResponse: (response: RuntimeResponse) => void
      ) => boolean | void
    ) => void;
  };
}

export interface ChromeStorageAreaLike {
  get: (keys: string | string[]) => Promise<Record<string, unknown>>;
  set: (items: Record<string, unknown>) => Promise<void>;
  remove: (keys: string | string[]) => Promise<void>;
}

export interface ChromeGlobalLike {
  runtime: ChromeRuntimeLike;
  storage: {
    local: ChromeStorageAreaLike;
  };
}
