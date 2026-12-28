export type SemanticCategory =
  | "building"
  | "road"
  | "path"
  | "water"
  | "parcel"
  | "address"
  | "landuse"
  | "unclassified";

const PATH_HIGHWAYS = new Set(["footway", "path", "track", "cycleway", "steps", "bridleway", "pedestrian"]);

/**
 * Normalizes feature properties from OSM, Catastro INSPIRE, and Overture Maps
 * into a shared semantic category so cross-source comparison works across providers.
 */
export function normalizeSemanticCategory(properties: GeoJSON.GeoJsonProperties): SemanticCategory {
  if (!properties || typeof properties !== "object") return "unclassified";
  const props = properties as Record<string, unknown>;

  // 1. OSM tags
  if (typeof props.building === "string" && props.building && props.building !== "no" && props.building !== "false") {
    return "building";
  }
  if (props.building === true) return "building";
  if (typeof props.highway === "string" && props.highway) {
    return PATH_HIGHWAYS.has(props.highway.toLowerCase()) ? "path" : "road";
  }
  if (props.waterway || props.natural === "water") return "water";

  // 2. Overture Maps / generic class & subtype
  const rawClass = String(props.class ?? props.subtype ?? props.theme ?? "").toLowerCase();
  if (rawClass.includes("building") || rawClass === "house" || rawClass === "residential_building") {
    return "building";
  }
  if (rawClass === "road" || rawClass === "segment" || rawClass === "transportation") return "road";
  if (rawClass === "footway" || rawClass === "path" || rawClass === "track") return "path";
  if (rawClass === "water" || rawClass === "waterway" || rawClass === "river") return "water";
  if (rawClass === "address") return "address";

  // 3. Catastro INSPIRE attributes
  if (
    props.currentUse !== undefined ||
    props.numberOfFloorsAboveGround !== undefined ||
    props.conditionOfConstruction !== undefined ||
    String(props.localId ?? "").toUpperCase().includes("ES.SDGC.BU")
  ) {
    return "building";
  }
  if (
    props.nationalCadastralReference !== undefined ||
    props.areaValue !== undefined ||
    String(props.localId ?? "").toUpperCase().includes("ES.SDGC.CP")
  ) {
    return "parcel";
  }
  if (props.locatorDesignator !== undefined || String(props.localId ?? "").toUpperCase().includes("ES.SDGC.AD")) {
    return "address";
  }

  if (props.landuse || rawClass.includes("land")) return "landuse";
  return "unclassified";
}
