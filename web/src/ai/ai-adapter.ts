import type { ProvenanceMetadata, Wgs84Bounds } from "../core/types";

export interface AIDetectionTargetClass {
  id: string;
  label: string;
}

export const DEFAULT_AI_DETECTION_CLASSES: readonly AIDetectionTargetClass[] = [
  { id: "building", label: "Edificios" },
  { id: "road", label: "Carreteras y caminos" },
  { id: "sidewalk", label: "Aceras" },
  { id: "wall_fence", label: "Muros y vallas" },
  { id: "street_lamp", label: "Farolas" },
  { id: "traffic_sign", label: "Señalización" },
  { id: "urban_furniture", label: "Mobiliario urbano" },
  { id: "terrain_feature", label: "Elementos del terreno" }
];

export interface AICostEstimate {
  providerId: string;
  model: string;
  estimatedRequests: number;
  estimatedCostUsd: number;
  tier: "free" | "included-quota" | "low-cost" | "paid";
  notes: string;
}

export interface AIConsentGrant {
  granted: boolean;
  providerId: string;
  grantedAt: string;
  allowsPrivateUserData: boolean;
  allowsUserPhotos: boolean;
}

export interface AISpendingCap {
  maxSessionUsd: number;
  spentSessionUsd: number;
}

export interface AIDetectionRequest {
  zoneId: string;
  bounds: Wgs84Bounds;
  targetClasses: string[];
  sourceImageryLabel: string;
  sourceImageryDate: string;
  containsPrivateUserData: boolean;
  containsUserPhotos: boolean;
  imagePayloadBase64?: string;
}

export interface AIDetectedFeature {
  feature: GeoJSON.Feature;
  targetClass: string;
  confidence: number;
  provenance: ProvenanceMetadata;
}

export interface AIDetectionResponse {
  providerId: string;
  model: string;
  modelVersion: string;
  executedAt: string;
  actualCostUsd: number;
  detections: AIDetectedFeature[];
  warnings: string[];
}

export interface AIProviderAdapter {
  readonly id: string;
  readonly displayName: string;
  readonly model: string;
  readonly modelVersion: string;
  readonly pricingTier: "free" | "included-quota" | "low-cost" | "paid";
  estimateCost(request: AIDetectionRequest): AICostEstimate;
  detect(request: AIDetectionRequest, signal?: AbortSignal): Promise<AIDetectionResponse>;
}

/**
 * Enforces EarthDetail's mandatory AI governance rules before invoking any external adapter:
 * - Explicit user privacy consent before sending private data or photographs.
 * - Pre-run cost estimate and hard session spending cap enforcement.
 * - Full provenance traceability on every returned detection.
 * - Never requires local model downloads and never bypasses human review.
 */
export class AIGovernanceRunner {
  private spentSessionUsd = 0;

  constructor(private maxSessionUsd = 0) {
    if (!Number.isFinite(maxSessionUsd) || maxSessionUsd < 0) {
      throw new Error("El límite de gasto de IA debe ser un número finito mayor o igual a 0.");
    }
  }

  getSpendingState(): AISpendingCap {
    return {
      maxSessionUsd: this.maxSessionUsd,
      spentSessionUsd: this.spentSessionUsd
    };
  }

  setMaxSessionUsd(limitUsd: number): void {
    if (!Number.isFinite(limitUsd) || limitUsd < 0) {
      throw new Error("El límite de gasto debe ser un número finito mayor o igual a 0.");
    }
    this.maxSessionUsd = limitUsd;
  }

  estimate(adapter: AIProviderAdapter, request: AIDetectionRequest): AICostEstimate {
    return adapter.estimateCost(request);
  }

  async runDetection(
    adapter: AIProviderAdapter,
    request: AIDetectionRequest,
    consent: AIConsentGrant,
    signal?: AbortSignal
  ): Promise<AIDetectionResponse> {
    if (!consent.granted || consent.providerId !== adapter.id) {
      throw new Error(
        `Consentimiento explícito requerido antes de enviar datos al proveedor externo '${adapter.displayName}'.`
      );
    }
    if (request.containsPrivateUserData && !consent.allowsPrivateUserData) {
      throw new Error("Consentimiento insuficiente: el usuario no autorizó enviar datos privados a la API externa.");
    }
    if (request.containsUserPhotos && !consent.allowsUserPhotos) {
      throw new Error("Consentimiento insuficiente: el usuario no autorizó enviar fotografías a la API externa.");
    }

    const estimate = adapter.estimateCost(request);
    if (!Number.isFinite(estimate.estimatedCostUsd) || estimate.estimatedCostUsd < 0) {
      throw new Error("La estimación de coste del proveedor IA no es válida.");
    }
    if (this.spentSessionUsd + estimate.estimatedCostUsd > this.maxSessionUsd + 1e-9) {
      throw new Error(
        `El coste estimado ($${estimate.estimatedCostUsd.toFixed(4)}) supera el límite de gasto configurado ($${this.maxSessionUsd.toFixed(4)}, consumido: $${this.spentSessionUsd.toFixed(4)}).`
      );
    }
    if (signal?.aborted) {
      throw new DOMException("Trabajo de IA detenido por el usuario.", "AbortError");
    }

    const result = await adapter.detect(request, signal);
    const billed = Number.isFinite(result.actualCostUsd) && result.actualCostUsd >= 0
      ? result.actualCostUsd
      : estimate.estimatedCostUsd;
    this.spentSessionUsd += billed;
    return result;
  }
}
