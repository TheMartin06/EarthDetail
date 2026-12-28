import type { ProvenanceMetadata, WmsLayerConfig } from "../core/types";

export const PNOA_MAXIMUM_CURRENT_WMS = "https://www.ign.es/wms-inspire/pnoa-ma";
export const PNOA_HISTORICAL_WMS = "https://www.ign.es/wms/pnoa-historico";

export interface PnoaLayerPreset {
  id: string;
  name: string;
  wmsConfig: WmsLayerConfig;
  provenance: ProvenanceMetadata;
}

export const PNOA_PRESETS: readonly PnoaLayerPreset[] = [
  {
    id: "pnoa-ma-ortho",
    name: "PNOA Máxima Actualidad (WMS IGN)",
    wmsConfig: {
      endpoint: PNOA_MAXIMUM_CURRENT_WMS,
      layers: "OI.OrthoimageCoverage",
      format: "image/png",
      transparent: false,
      version: "1.3.0",
      attribution: "© Instituto Geográfico Nacional (IGN) / PNOA"
    },
    provenance: {
      provider: "Instituto Geográfico Nacional (IGN)",
      product: "PNOA Máxima Actualidad WMS (OI.OrthoimageCoverage)",
      sourceUrl: PNOA_MAXIMUM_CURRENT_WMS,
      licence: "Condiciones de licencia de uso IGN / CC BY 4.0 (verificar vigencia del producto)",
      attribution: "© Instituto Geográfico Nacional (IGN) / PNOA",
      acquiredAt: new Date().toISOString(),
      sourceCrs: "EPSG:4326 / EPSG:3857 (servicio WMS)",
      evidenceClass: "observed",
      quality: {
        spatialResolution: "0.25 m/px típico (hasta 0.15 m en zonas urbanas; Sentinel-2 a escalas pequeñas)",
        positionalAccuracy: "Variable por vuelo y mosaico; una ortofoto de alta resolución no garantiza precisión milimétrica",
        limitations: [
          "Servicio WMS de visualización; no equivale a descarga de ortofoto original COG.",
          "La fecha de vuelo exacta varía por píxel/hoja MTN25."
        ]
      },
      processing: ["Capa WMS 1.3.0 de solo visualización integrada directamente en el visor web"]
    }
  },
  {
    id: "pnoa-historico-ortho",
    name: "PNOA Histórico (WMS IGN)",
    wmsConfig: {
      endpoint: PNOA_HISTORICAL_WMS,
      layers: "pnoa",
      format: "image/png",
      transparent: false,
      version: "1.3.0",
      attribution: "© Instituto Geográfico Nacional (IGN) / PNOA Histórico"
    },
    provenance: {
      provider: "Instituto Geográfico Nacional (IGN)",
      product: "PNOA Histórico WMS",
      sourceUrl: PNOA_HISTORICAL_WMS,
      licence: "Condiciones de licencia de uso IGN / CC BY 4.0",
      attribution: "© Instituto Geográfico Nacional (IGN) / PNOA Histórico",
      acquiredAt: new Date().toISOString(),
      sourceCrs: "EPSG:4326 / EPSG:3857 (servicio WMS)",
      evidenceClass: "observed",
      quality: {
        spatialResolution: "Variable según año de vuelo (0.25 m – 0.50 m)",
        positionalAccuracy: "Histórica; validar frente a ediciones actuales",
        limitations: [
          "Servicio WMS de visualización histórica; no constituye dataset descargado."
        ]
      },
      processing: ["Capa WMS histórica de solo visualización"]
    }
  }
];

export interface WmsCapabilitiesSummary {
  ok: boolean;
  corsBlocked: boolean;
  endpoint: string;
  layerNames: string[];
  error?: string;
}

export async function inspectPnoaCapabilities(
  endpoint = PNOA_MAXIMUM_CURRENT_WMS,
  fetchImpl: typeof fetch = fetch
): Promise<WmsCapabilitiesSummary> {
  if (!endpoint.startsWith("https://") || endpoint.includes("?") || endpoint.includes("#")) {
    throw new Error("El endpoint WMS debe ser una URL HTTPS limpia.");
  }
  const url = `${endpoint}?SERVICE=WMS&REQUEST=GetCapabilities&VERSION=1.3.0`;
  try {
    const response = await fetchImpl(url, {
      headers: { Accept: "application/xml,text/xml" }
    });
    if (!response.ok) {
      return { ok: false, corsBlocked: false, endpoint, layerNames: [], error: `WMS respondió HTTP ${response.status}.` };
    }
    const text = await response.text();
    if (text.length > 5 * 1024 * 1024) {
      return { ok: false, corsBlocked: false, endpoint, layerNames: [], error: "La respuesta WMS supera 5 MiB." };
    }
    if (/<!\s*(?:DOCTYPE|ENTITY)\b/i.test(text)) {
      return { ok: false, corsBlocked: false, endpoint, layerNames: [], error: "XML WMS rechazado por contener DTD/ENTITY." };
    }
    const layerNames: string[] = [];
    const matches = text.matchAll(/<(?:\w+:)?Layer\b[\s\S]*?<(?:\w+:)?Name>([^<]+)<\/(?:\w+:)?Name>/gi);
    for (const match of matches) {
      const name = match[1].trim();
      if (name && !layerNames.includes(name)) layerNames.push(name);
    }
    return { ok: true, corsBlocked: false, endpoint, layerNames };
  } catch (error) {
    const message = error instanceof Error ? error.message : "Error de red";
    const corsBlocked = /failed to fetch|cors|networkerror|load failed/i.test(message);
    return {
      ok: false,
      corsBlocked,
      endpoint,
      layerNames: [],
      error: corsBlocked
        ? "El navegador bloqueó GetCapabilities por CORS; la visualización de teselas WMS en el mapa sigue funcionando directamente."
        : message
    };
  }
}
