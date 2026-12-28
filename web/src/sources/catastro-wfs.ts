import { EARTH_RADIUS_METERS, toRadians } from "../geometry-metrics";
import { validateWgs84Bounds, type ProvenanceMetadata, type Wgs84Bounds } from "../core/types";

export type CatastroTheme = "parcels" | "buildings" | "addresses";

export const CATASTRO_WFS_ENDPOINTS: Record<CatastroTheme, string> = {
  parcels: "https://ovc.catastro.meh.es/INSPIRE/wfsCP.aspx",
  buildings: "https://ovc.catastro.meh.es/INSPIRE/wfsBU.aspx",
  addresses: "https://ovc.catastro.meh.es/INSPIRE/wfsAD.aspx"
};

export const CATASTRO_TYPENAMES: Record<CatastroTheme, string> = {
  parcels: "CP.CADASTRALPARCEL",
  buildings: "BU.BUILDING",
  addresses: "AD.ADDRESS"
};

export const CATASTRO_MAX_AREA_M2 = 4_000_000;
export const CATASTRO_MAX_FEATURES = 5_000;

export function estimateSphericalBboxAreaM2(bounds: Wgs84Bounds): number {
  const [west, south, east, north] = validateWgs84Bounds(bounds);
  const lonSpan = toRadians(east - west);
  const latSpan = Math.sin(toRadians(north)) - Math.sin(toRadians(south));
  return EARTH_RADIUS_METERS * EARTH_RADIUS_METERS * lonSpan * latSpan;
}

/**
 * Infers the Spanish official UTM EPSG code from WGS84 longitude:
 * - Canary Islands (zone 28N): EPSG:4083 (REGCAN95 / UTM 28N)
 * - Peninsula & Balearics (zones 29N-31N): EPSG:25829, 25830, 25831 (ETRS89)
 */
export function inferSpanishUtmEpsg(bounds: Wgs84Bounds): number {
  const [west, south, east, north] = validateWgs84Bounds(bounds);
  const centerLon = (west + east) / 2;
  const centerLat = (south + north) / 2;
  const utmZone = Math.floor((centerLon + 180) / 6) + 1;
  if (utmZone === 28 && centerLat >= 27 && centerLat <= 30) {
    return 4083;
  }
  if (utmZone >= 29 && utmZone <= 31) {
    return 25800 + utmZone;
  }
  throw new Error(
    `El área seleccionada (huso UTM ${utmZone}N) queda fuera de las zonas UTM españolas admitidas por Catastro INSPIRE (28N–31N).`
  );
}

export function buildCatastroCapabilitiesUrl(theme: CatastroTheme): string {
  const endpoint = CATASTRO_WFS_ENDPOINTS[theme];
  return `${endpoint}?service=WFS&version=2.0.0&request=GetCapabilities`;
}

export function buildCatastroWgs84GetFeatureUrl(theme: CatastroTheme, bounds: Wgs84Bounds): string {
  const validBounds = validateWgs84Bounds(bounds);
  const areaM2 = estimateSphericalBboxAreaM2(validBounds);
  if (areaM2 > CATASTRO_MAX_AREA_M2) {
    throw new Error(
      `El área (${(areaM2 / 1_000_000).toFixed(2)} km²) supera el límite oficial de 4 km² de Catastro WFS.`
    );
  }
  const [west, south, east, north] = validBounds;
  const params = new URLSearchParams({
    service: "WFS",
    version: "2.0.0",
    request: "GetFeature",
    typenames: CATASTRO_TYPENAMES[theme],
    count: String(CATASTRO_MAX_FEATURES),
    srsname: "EPSG::4326",
    bbox: `${south.toFixed(6)},${west.toFixed(6)},${north.toFixed(6)},${east.toFixed(6)},EPSG:4326`
  });
  return `${CATASTRO_WFS_ENDPOINTS[theme]}?${params.toString()}`;
}

export interface CatastroInspectionResult {
  ok: boolean;
  corsBlocked: boolean;
  theme: CatastroTheme;
  endpoint: string;
  suggestedEpsg: number | null;
  areaKm2: number;
  within4Km2Limit: boolean;
  capabilitiesUrl: string;
  boundedGetFeatureUrl: string | null;
  featureTypes: string[];
  guidance: string;
  provenanceTemplate: ProvenanceMetadata;
}

export async function inspectCatastroForBounds(
  theme: CatastroTheme,
  bounds: Wgs84Bounds,
  fetchImpl: typeof fetch = fetch
): Promise<CatastroInspectionResult> {
  const validBounds = validateWgs84Bounds(bounds);
  const areaM2 = estimateSphericalBboxAreaM2(validBounds);
  const within4Km2Limit = areaM2 <= CATASTRO_MAX_AREA_M2;
  let suggestedEpsg: number | null = null;
  try {
    suggestedEpsg = inferSpanishUtmEpsg(validBounds);
  } catch {
    suggestedEpsg = null;
  }

  const endpoint = CATASTRO_WFS_ENDPOINTS[theme];
  const capabilitiesUrl = buildCatastroCapabilitiesUrl(theme);
  const boundedGetFeatureUrl = within4Km2Limit ? buildCatastroWgs84GetFeatureUrl(theme, validBounds) : null;

  const provenanceTemplate: ProvenanceMetadata = {
    provider: "Dirección General del Catastro (España)",
    product: `INSPIRE WFS ${theme} (${CATASTRO_TYPENAMES[theme]})`,
    sourceUrl: boundedGetFeatureUrl ?? capabilitiesUrl,
    licence: "CC BY 4.0 DG Catastro (revisar condiciones vigentes antes de redistribuir)",
    attribution: "© Dirección General del Catastro, España",
    acquiredAt: new Date().toISOString(),
    sourceCrs: suggestedEpsg ? `EPSG:${suggestedEpsg} / EPSG:4326` : "EPSG:4326",
    evidenceClass: "observed",
    quality: {
      spatialResolution: "Cartografía catastral urbana/rústica (escala 1:500 – 1:5000)",
      positionalAccuracy: "Geometría administrativa catastral; puede diferir de la huella real sobre ortofoto",
      limitations: [
        "Límite oficial de servicio: 4 km² y 5.000 entidades por petición.",
        "País Vasco y Navarra disponen de catastros forales propios fuera de DG Catastro."
      ]
    },
    processing: ["Inspección browser-first de servicio Catastro INSPIRE WFS 2.0.0"]
  };

  try {
    const response = await fetchImpl(capabilitiesUrl, { headers: { Accept: "application/xml,text/xml" } });
    if (!response.ok) {
      return {
        ok: false,
        corsBlocked: false,
        theme,
        endpoint,
        suggestedEpsg,
        areaKm2: areaM2 / 1_000_000,
        within4Km2Limit,
        capabilitiesUrl,
        boundedGetFeatureUrl,
        featureTypes: [],
        guidance: `Catastro WFS devolvió HTTP ${response.status}.`,
        provenanceTemplate
      };
    }
    const xml = await response.text();
    if (/<!\s*(?:DOCTYPE|ENTITY)\b/i.test(xml)) {
      throw new Error("Respuesta XML de Catastro rechazada por contener DTD/ENTITY.");
    }
    const featureTypes: string[] = [];
    for (const match of xml.matchAll(/<(?:\w+:)?FeatureType\b[\s\S]*?<(?:\w+:)?Name>([^<]+)<\/(?:\w+:)?Name>/gi)) {
      const name = match[1].trim();
      if (name && !featureTypes.includes(name)) featureTypes.push(name);
    }
    return {
      ok: true,
      corsBlocked: false,
      theme,
      endpoint,
      suggestedEpsg,
      areaKm2: areaM2 / 1_000_000,
      within4Km2Limit,
      capabilitiesUrl,
      boundedGetFeatureUrl,
      featureTypes,
      guidance: within4Km2Limit
        ? "Servicio WFS accesible. Puedes abrir el enlace acotado o usar la CLI auxiliar para convertir GML a GeoJSON verificado."
        : "El área supera 4 km²; divide la zona en subzonas antes de descargar.",
      provenanceTemplate
    };
  } catch (error) {
    const message = error instanceof Error ? error.message : "Error de red";
    const corsBlocked = /failed to fetch|cors|networkerror|load failed/i.test(message);
    return {
      ok: false,
      corsBlocked,
      theme,
      endpoint,
      suggestedEpsg,
      areaKm2: areaM2 / 1_000_000,
      within4Km2Limit,
      capabilitiesUrl,
      boundedGetFeatureUrl,
      featureTypes: [],
      guidance: corsBlocked
        ? "Catastro INSPIRE bloquea peticiones fetch directas desde navegador por CORS. Usa el enlace oficial acotado para descargar el GML o la CLI auxiliar `earthdetail catastro download` + `export-geojson`, e importa el GeoJSON aquí."
        : message,
      provenanceTemplate
    };
  }
}
