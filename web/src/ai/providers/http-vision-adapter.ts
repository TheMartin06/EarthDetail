import type {
  AICostEstimate,
  AIDetectedFeature,
  AIDetectionRequest,
  AIDetectionResponse,
  AIProviderAdapter
} from "../ai-adapter";
import type { ProvenanceMetadata } from "../../core/types";

export interface HttpVisionProviderConfig {
  id: string;
  displayName: string;
  endpointUrl: string;
  model: string;
  modelVersion: string;
  pricingTier: "free" | "included-quota" | "low-cost" | "paid";
  costPerRequestUsd: number;
  apiKey?: string;
  fetchImpl?: typeof fetch;
}

function assertSafeHttpsEndpoint(rawUrl: string): URL {
  let parsed: URL;
  try {
    parsed = new URL(rawUrl);
  } catch {
    throw new Error("La URL del proveedor IA no es válida.");
  }
  if (parsed.protocol !== "https:") {
    throw new Error("El adaptador de IA externo requiere una URL HTTPS.");
  }
  if (parsed.username || parsed.password) {
    throw new Error("La URL del proveedor IA no debe contener credenciales incrustadas.");
  }
  const host = parsed.hostname.toLowerCase();
  if (
    host === "localhost" ||
    host === "127.0.0.1" ||
    host === "::1" ||
    host.startsWith("10.") ||
    host.startsWith("192.168.") ||
    host === "169.254.169.254"
  ) {
    throw new Error("Se bloqueó una dirección local/privada como endpoint remoto de IA.");
  }
  return parsed;
}

/**
 * Provider-agnostic external HTTPS vision/geospatial detection adapter.
 * Keeps credentials in memory only (never written to git or local storage)
 * and maps responses into provenance-tagged candidate features for human review.
 */
export class GenericVisionAPIAdapter implements AIProviderAdapter {
  readonly id: string;
  readonly displayName: string;
  readonly model: string;
  readonly modelVersion: string;
  readonly pricingTier: "free" | "included-quota" | "low-cost" | "paid";
  private readonly endpointUrl: string;
  private readonly costPerRequestUsd: number;
  private readonly apiKey?: string;
  private readonly fetchImpl: typeof fetch;

  constructor(config: HttpVisionProviderConfig) {
    assertSafeHttpsEndpoint(config.endpointUrl);
    this.id = config.id.trim();
    this.displayName = config.displayName.trim();
    this.endpointUrl = config.endpointUrl;
    this.model = config.model.trim();
    this.modelVersion = config.modelVersion.trim();
    this.pricingTier = config.pricingTier;
    this.costPerRequestUsd = Math.max(0, config.costPerRequestUsd);
    this.apiKey = config.apiKey;
    this.fetchImpl = config.fetchImpl ?? fetch;
  }

  estimateCost(_request: AIDetectionRequest): AICostEstimate {
    return {
      providerId: this.id,
      model: this.model,
      estimatedRequests: 1,
      estimatedCostUsd: this.costPerRequestUsd,
      tier: this.pricingTier,
      notes: this.costPerRequestUsd === 0
        ? "Cuota gratuita o sin cargo estimado por petición."
        : `Estimación orientativa: $${this.costPerRequestUsd.toFixed(4)} por solicitud.`
    };
  }

  async detect(request: AIDetectionRequest, signal?: AbortSignal): Promise<AIDetectionResponse> {
    const executedAt = new Date().toISOString();
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      Accept: "application/json"
    };
    if (this.apiKey) {
      headers.Authorization = `Bearer ${this.apiKey}`;
    }

    const response = await this.fetchImpl(this.endpointUrl, {
      method: "POST",
      headers,
      body: JSON.stringify({
        model: this.model,
        zone_id: request.zoneId,
        bbox_wgs84: request.bounds,
        target_classes: request.targetClasses,
        imagery_source: request.sourceImageryLabel,
        imagery_date: request.sourceImageryDate,
        ...(request.imagePayloadBase64 ? { image_base64: request.imagePayloadBase64 } : {})
      }),
      signal
    });

    if (!response.ok) {
      throw new Error(`El proveedor IA '${this.displayName}' respondió HTTP ${response.status}.`);
    }

    const payload = await response.json() as {
      detections?: Array<{
        class?: string;
        confidence?: number;
        geometry?: GeoJSON.Geometry;
        properties?: Record<string, unknown>;
      }>;
      actual_cost_usd?: number;
      warnings?: string[];
    };

    const rawDetections = Array.isArray(payload.detections) ? payload.detections : [];
    const detections: AIDetectedFeature[] = [];
    for (const [index, item] of rawDetections.entries()) {
      if (!item || !item.geometry || typeof item.geometry !== "object") continue;
      const confidence = typeof item.confidence === "number" && Number.isFinite(item.confidence)
        ? Math.max(0, Math.min(1, item.confidence))
        : 0.5;
      const targetClass = typeof item.class === "string" && item.class.trim() ? item.class.trim() : "unknown";
      const provenance: ProvenanceMetadata = {
        provider: this.displayName,
        product: `Detección IA (${this.model} ${this.modelVersion})`,
        sourceUrl: this.endpointUrl,
        licence: "Resultado derivado de inferencia IA; revisar compatibilidad con fuente de imagen y política OSM",
        attribution: `IA: ${this.displayName} (${this.model}) sobre ${request.sourceImageryLabel}`,
        acquiredAt: executedAt,
        sourceCrs: "EPSG:4326",
        evidenceClass: "detected",
        quality: {
          spatialResolution: `Dependiente de ${request.sourceImageryLabel}`,
          positionalAccuracy: "No verificada automáticamente; requiere contraste humano",
          detectionUncertainty: Number((1 - confidence).toFixed(3)),
          limitations: [
            "Detección generada por modelo externo vía API; no es verdad verificada.",
            "Requiere revisión humana obligatoria antes de cualquier uso o exportación."
          ]
        },
        processing: [
          `Inferencia vía adaptador externo '${this.id}' (${this.model} ${this.modelVersion})`,
          `Imagen de referencia: ${request.sourceImageryLabel} (${request.sourceImageryDate})`
        ],
        aiTrace: {
          provider: this.displayName,
          model: this.model,
          version: this.modelVersion,
          executedAt,
          confidence,
          estimatedCostUsd: this.costPerRequestUsd
        }
      };

      detections.push({
        targetClass,
        confidence,
        provenance,
        feature: {
          type: "Feature",
          id: `ai-${this.id}-${index + 1}`,
          geometry: item.geometry,
          properties: {
            ...(item.properties ?? {}),
            detected_class: targetClass,
            confidence
          }
        }
      });
    }

    return {
      providerId: this.id,
      model: this.model,
      modelVersion: this.modelVersion,
      executedAt,
      actualCostUsd: typeof payload.actual_cost_usd === "number" && Number.isFinite(payload.actual_cost_usd)
        ? payload.actual_cost_usd
        : this.costPerRequestUsd,
      detections,
      warnings: Array.isArray(payload.warnings) ? payload.warnings.map(String) : []
    };
  }
}
