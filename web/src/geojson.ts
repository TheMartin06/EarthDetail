const WGS84_NAMES = new Set(["EPSG:4326","urn:ogc:def:crs:EPSG::4326","http://www.opengis.net/def/crs/EPSG/0/4326","CRS:84","OGC:CRS84","urn:ogc:def:crs:OGC:1.3:CRS84"]);

export function validateFeatureCollection(value: unknown): GeoJSON.FeatureCollection {
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new Error("El archivo no contiene un objeto GeoJSON.");
  const collection = value as Partial<GeoJSON.FeatureCollection> & { crs?: unknown };
  if (collection.type !== "FeatureCollection" || !Array.isArray(collection.features)) throw new Error("Se esperaba un GeoJSON FeatureCollection.");
  validateCrs(collection.crs);
  for (const [index, feature] of collection.features.entries()) {
    if (!feature || typeof feature !== "object" || feature.type !== "Feature") throw new Error(`La entidad ${index + 1} no es una Feature válida.`);
    if (feature.properties !== null && (typeof feature.properties !== "object" || Array.isArray(feature.properties))) throw new Error(`Las propiedades de la entidad ${index + 1} no son válidas.`);
    if (feature.geometry !== null) validateGeometry(feature.geometry, index);
  }
  return collection as GeoJSON.FeatureCollection;
}

function validateCrs(crs: unknown): void {
  if (crs === undefined) return;
  if (!crs || typeof crs !== "object" || Array.isArray(crs)) throw new Error("La declaración CRS de GeoJSON no es válida; se requiere EPSG:4326.");
  const candidate = crs as { type?: unknown; properties?: { name?: unknown } };
  const name = candidate.properties?.name;
  if (candidate.type !== "name" || typeof name !== "string" || !WGS84_NAMES.has(name)) throw new Error("GeoJSON debe utilizar EPSG:4326 / CRS84; reproyecta los datos antes de importarlos.");
}

function validateGeometry(geometry: GeoJSON.Geometry, featureIndex: number): void {
  if (!geometry || typeof geometry !== "object" || Array.isArray(geometry)) throw new Error(`Geometría no válida en la entidad ${featureIndex + 1}.`);
  if (geometry.type === "GeometryCollection") {
    if (!Array.isArray(geometry.geometries)) throw new Error(`GeometryCollection no válida en la entidad ${featureIndex + 1}.`);
    for (const child of geometry.geometries) validateGeometry(child, featureIndex);
    return;
  }
  const visit = (value: unknown): void => {
    if (!Array.isArray(value) || value.length === 0) throw new Error(`Coordenadas GeoJSON no válidas en la entidad ${featureIndex + 1}.`);
    if (typeof value[0] === "number") {
      if (value.length < 2 || !value.every(v => typeof v === "number" && Number.isFinite(v))) throw new Error(`Posición GeoJSON no válida en la entidad ${featureIndex + 1}.`);
      const [longitude, latitude] = value as number[];
      if (longitude < -180 || longitude > 180 || latitude < -90 || latitude > 90) throw new Error(`Coordenadas fuera de WGS84 en la entidad ${featureIndex + 1}.`);
      return;
    }
    for (const child of value) visit(child);
  };
  visit(geometry.coordinates);
}
