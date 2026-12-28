import { estimateSphericalBboxAreaM2 } from "./catastro-wfs";
import { validateWgs84Bounds, type ProvenanceMetadata, type Wgs84Bounds } from "../core/types";

export const OVERTURE_STAC_CATALOG_URL = "https://stac.overturemaps.org/catalog.json";
export const OVERTURE_MAX_BBOX_DEG = 2.0;
export const OVERTURE_MAX_AREA_M2 = 100_000_000; // 100 km²

export interface OvertureReleaseInfo {
  ok: boolean;
  corsBlocked: boolean;
  releaseId: string | null;
  catalogUrl: string;
  areaKm2: number;
  withinLocalLimit: boolean;
  guidance: string;
  provenanceTemplate: ProvenanceMetadata;
}

export async function discoverOvertureForBounds(
  bounds: Wgs84Bounds,
  featureType = "building",
  fetchImpl: typeof fetch = fetch
): Promise<OvertureReleaseInfo> {
  const validBounds = validateWgs84Bounds(bounds);
  const [west, south, east, north] = validBounds;
  const areaM2 = estimateSphericalBboxAreaM2(validBounds);
  const withinLocalLimit =
    east - west <= OVERTURE_MAX_BBOX_DEG &&
    north - south <= OVERTURE_MAX_BBOX_DEG &&
    areaM2 <= OVERTURE_MAX_AREA_M2;

  const baseProvenance = (releaseId: string | null): ProvenanceMetadata => ({
    provider: "Overture Maps Foundation and contributing data sources",
    product: `Overture ${featureType} (${releaseId ?? "release pendiente"})`,
    sourceUrl: releaseId ? `https://stac.overturemaps.org/${releaseId}/catalog.json` : OVERTURE_STAC_CATALOG_URL,
    licence: "CDLA-Permissive-2.0 por defecto (con excepciones ODbL 1.0 según fuente; verificar antes de redistribuir)",
    attribution: "© Overture Maps Foundation and contributors",
    acquiredAt: new Date().toISOString(),
    sourceCrs: "EPSG:4326",
    evidenceClass: "observed",
    quality: {
      spatialResolution: "Vector global multi-fuente (OSM, Microsoft/Google footprints, Esri, etc.)",
      positionalAccuracy: "Variable por región y contribuidor; contraste obligatorio con PNOA/Catastro",
      limitations: [
        "La adquisición directa de GeoParquet en navegador requiere lectura por rangos; utiliza el extracto acotado GeoJSON o CLI auxiliar."
      ]
    },
    processing: ["Descubrimiento STAC oficial de release Overture Maps"]
  });

  try {
    const response = await fetchImpl(OVERTURE_STAC_CATALOG_URL, { headers: { Accept: "application/json" } });
    if (!response.ok) {
      return {
        ok: false,
        corsBlocked: false,
        releaseId: null,
        catalogUrl: OVERTURE_STAC_CATALOG_URL,
        areaKm2: areaM2 / 1_000_000,
        withinLocalLimit,
        guidance: `Overture STAC devolvió HTTP ${response.status}.`,
        provenanceTemplate: baseProvenance(null)
      };
    }
    const text = await response.text();
    if (text.length > 2 * 1024 * 1024) {
      throw new Error("El catálogo STAC de Overture supera 2 MiB.");
    }
    const parsed = JSON.parse(text) as { latest?: unknown };
    const latest = typeof parsed.latest === "string" ? parsed.latest.trim() : "";
    if (!latest || latest.length > 40 || latest.includes("..") || !/^[A-Za-z0-9.-]+$/.test(latest)) {
      throw new Error("Identificador de release STAC de Overture no válido.");
    }
    return {
      ok: true,
      corsBlocked: false,
      releaseId: latest,
      catalogUrl: `https://stac.overturemaps.org/${latest}/catalog.json`,
      areaKm2: areaM2 / 1_000_000,
      withinLocalLimit,
      guidance: withinLocalLimit
        ? `Release oficial detectada: ${latest}. Área (${(areaM2 / 1_000_000).toFixed(2)} km²) dentro del límite local de 100 km². Importa un extracto GeoJSON derivado o prepáralo con la CLI auxiliar.`
        : `Release oficial: ${latest}, pero el área supera el límite local de 100 km².`,
      provenanceTemplate: baseProvenance(latest)
    };
  } catch (error) {
    const message = error instanceof Error ? error.message : "Error de red";
    const corsBlocked = /failed to fetch|cors|networkerror|load failed/i.test(message);
    return {
      ok: false,
      corsBlocked,
      releaseId: null,
      catalogUrl: OVERTURE_STAC_CATALOG_URL,
      areaKm2: areaM2 / 1_000_000,
      withinLocalLimit,
      guidance: corsBlocked
        ? "El navegador bloqueó el catálogo STAC por CORS; importa localmente un extracto GeoJSON derivado de Overture."
        : message,
      provenanceTemplate: baseProvenance(null)
    };
  }
}
