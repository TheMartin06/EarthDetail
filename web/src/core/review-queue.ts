import { canonicalJson, sha256Hex } from "./hash";
import type { ProvenanceMetadata, ReviewCandidate, ReviewStatus } from "./types";

export interface CreateCandidateParams {
  projectId: string;
  zoneId: string;
  sourceLayerId: string;
  sourceLabel: string;
  feature: GeoJSON.Feature;
  provenance: ProvenanceMetadata;
  confidence?: number;
  note?: string;
  now?: string;
}

export async function createReviewCandidate(params: CreateCandidateParams): Promise<ReviewCandidate> {
  if (!params.projectId.trim() || !params.zoneId.trim() || !params.sourceLabel.trim()) {
    throw new Error("projectId, zoneId y sourceLabel son obligatorios para crear un candidato.");
  }
  if (!params.feature || params.feature.type !== "Feature" || !params.feature.geometry) {
    throw new Error("El candidato debe incluir una Feature GeoJSON con geometría.");
  }
  if (
    params.confidence !== undefined &&
    (!Number.isFinite(params.confidence) || params.confidence < 0 || params.confidence > 1)
  ) {
    throw new Error("La confianza del candidato debe estar entre 0 y 1.");
  }

  const fingerprint = canonicalJson([
    params.projectId,
    params.zoneId,
    params.sourceLabel,
    params.feature.geometry,
    params.feature.properties ?? {}
  ]);
  const candidateId = (await sha256Hex(fingerprint)).slice(0, 20);
  const timestamp = params.now ?? new Date().toISOString();

  return {
    candidateId,
    projectId: params.projectId,
    zoneId: params.zoneId,
    sourceLayerId: params.sourceLayerId,
    sourceLabel: params.sourceLabel,
    status: "proposed",
    feature: structuredClone(params.feature),
    provenance: structuredClone(params.provenance),
    ...(params.confidence !== undefined ? { confidence: params.confidence } : {}),
    createdAt: timestamp,
    updatedAt: timestamp,
    history: [
      {
        status: "proposed",
        at: timestamp,
        note: params.note?.trim() || "Importado para revisión humana"
      }
    ]
  };
}

export function decideReviewCandidate(
  candidate: ReviewCandidate,
  decision: Exclude<ReviewStatus, "proposed">,
  note = "",
  now = new Date().toISOString()
): ReviewCandidate {
  if (decision !== "accepted" && decision !== "rejected") {
    throw new Error("La decisión de revisión debe ser 'accepted' o 'rejected'.");
  }
  if (candidate.status !== "proposed") {
    throw new Error("Solo se puede decidir sobre candidatos en estado 'proposed'.");
  }
  return {
    ...candidate,
    status: decision,
    updatedAt: now,
    history: [
      ...candidate.history,
      {
        status: decision,
        at: now,
        note: note.trim()
      }
    ]
  };
}

export function reopenReviewCandidate(
  candidate: ReviewCandidate,
  note = "Reabierto para nueva revisión",
  now = new Date().toISOString()
): ReviewCandidate {
  if (candidate.status === "proposed") return candidate;
  return {
    ...candidate,
    status: "proposed",
    updatedAt: now,
    history: [
      ...candidate.history,
      {
        status: "proposed",
        at: now,
        note: note.trim()
      }
    ]
  };
}

/**
 * Exports ONLY explicitly human-accepted candidates with full provenance,
 * geographic precision metadata, and audit history. Never mutates inputs
 * and never performs automatic OSM uploads.
 */
export function buildAcceptedCandidatesExport(candidates: ReviewCandidate[]): GeoJSON.FeatureCollection {
  const accepted = candidates
    .filter(item => item.status === "accepted")
    .sort((a, b) => a.candidateId.localeCompare(b.candidateId));

  const features: GeoJSON.Feature[] = accepted.map(item => ({
    type: "Feature",
    id: item.candidateId,
    geometry: structuredClone(item.feature.geometry),
    properties: {
      ...(item.feature.properties ?? {}),
      _earthdetail: {
        candidate_id: item.candidateId,
        project_id: item.projectId,
        zone_id: item.zoneId,
        source: item.sourceLabel,
        review_status: item.status,
        reviewed_at: item.updatedAt,
        confidence: item.confidence ?? null,
        provenance: structuredClone(item.provenance),
        review_history: structuredClone(item.history),
        osm_upload_policy: "human_review_required_never_auto_uploaded"
      }
    }
  }));

  return {
    type: "FeatureCollection",
    features
  };
}
