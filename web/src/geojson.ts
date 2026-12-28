const WGS84_NAMES = new Set([
  "EPSG:4326",
  "urn:ogc:def:crs:EPSG::4326",
  "http://www.opengis.net/def/crs/EPSG/0/4326",
  "CRS:84",
  "OGC:CRS84",
  "urn:ogc:def:crs:OGC:1.3:CRS84"
]);

const MAX_GEOMETRY_DEPTH = 32;

export function validateFeatureCollection(value: unknown): GeoJSON.FeatureCollection {
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    throw new Error("El archivo no contiene un objeto GeoJSON.");
  }
  const collection = value as Partial<GeoJSON.FeatureCollection> & { crs?: unknown };
  if (collection.type !== "FeatureCollection" || !Array.isArray(collection.features)) {
    throw new Error("Se esperaba un GeoJSON FeatureCollection.");
  }
  validateCrs(collection.crs);
  for (const [index, feature] of collection.features.entries()) {
    if (!feature || typeof feature !== "object" || Array.isArray(feature) || feature.type !== "Feature") {
      throw new Error(`La entidad ${index + 1} no es una Feature válida.`);
    }
    if (feature.properties !== null && (typeof feature.properties !== "object" || Array.isArray(feature.properties))) {
      throw new Error(`Las propiedades de la entidad ${index + 1} no son válidas.`);
    }
    if (feature.geometry !== null) {
      validateGeometry(feature.geometry, index, 0);
    }
  }
  return collection as GeoJSON.FeatureCollection;
}

function validateCrs(crs: unknown): void {
  if (crs === undefined || crs === null) return;
  if (typeof crs !== "object" || Array.isArray(crs)) {
    throw new Error("La declaración CRS de GeoJSON no es válida; se requiere EPSG:4326.");
  }
  const candidate = crs as { type?: unknown; properties?: { name?: unknown } };
  const name = candidate.properties?.name;
  if (candidate.type !== "name" || typeof name !== "string" || !WGS84_NAMES.has(name.trim())) {
    throw new Error("GeoJSON debe utilizar EPSG:4326 / CRS84; reproyecta los datos antes de importarlos.");
  }
}

function validatePosition(value: unknown, featureIndex: number): number[] {
  if (!Array.isArray(value) || value.length < 2 || !value.every(v => typeof v === "number" && Number.isFinite(v))) {
    throw new Error(`Posición GeoJSON no válida en la entidad ${featureIndex + 1}.`);
  }
  const [longitude, latitude] = value as number[];
  if (longitude < -180 || longitude > 180 || latitude < -90 || latitude > 90) {
    throw new Error(`Coordenadas fuera de WGS84 en la entidad ${featureIndex + 1}.`);
  }
  return value as number[];
}

function validatePositionArray(value: unknown, featureIndex: number, minLength: number): number[][] {
  if (!Array.isArray(value) || value.length < minLength) {
    throw new Error(`Coordenadas GeoJSON no válidas en la entidad ${featureIndex + 1}.`);
  }
  return value.map(item => validatePosition(item, featureIndex));
}

function positionsEqual(a: number[], b: number[]): boolean {
  return a.length === b.length && a.every((value, index) => value === b[index]);
}

function validateLinearRing(value: unknown, featureIndex: number): void {
  const ring = validatePositionArray(value, featureIndex, 4);
  if (!positionsEqual(ring[0], ring[ring.length - 1])) {
    throw new Error(`Anillo de polígono sin cerrar en la entidad ${featureIndex + 1}.`);
  }
}

function validatePolygonCoordinates(value: unknown, featureIndex: number): void {
  if (!Array.isArray(value) || value.length === 0) {
    throw new Error(`Coordenadas GeoJSON no válidas en la entidad ${featureIndex + 1}.`);
  }
  for (const ring of value) {
    validateLinearRing(ring, featureIndex);
  }
}

function validateGeometry(geometry: unknown, featureIndex: number, depth: number): void {
  if (depth > MAX_GEOMETRY_DEPTH) {
    throw new Error(`Geometría demasiado anidada en la entidad ${featureIndex + 1}.`);
  }
  if (!geometry || typeof geometry !== "object" || Array.isArray(geometry)) {
    throw new Error(`Geometría no válida en la entidad ${featureIndex + 1}.`);
  }
  const typed = geometry as { type?: unknown; coordinates?: unknown; geometries?: unknown };
  switch (typed.type) {
    case "Point":
      validatePosition(typed.coordinates, featureIndex);
      return;
    case "MultiPoint":
      validatePositionArray(typed.coordinates, featureIndex, 1);
      return;
    case "LineString":
      validatePositionArray(typed.coordinates, featureIndex, 2);
      return;
    case "MultiLineString":
      if (!Array.isArray(typed.coordinates) || typed.coordinates.length === 0) {
        throw new Error(`Coordenadas GeoJSON no válidas en la entidad ${featureIndex + 1}.`);
      }
      for (const line of typed.coordinates) {
        validatePositionArray(line, featureIndex, 2);
      }
      return;
    case "Polygon":
      validatePolygonCoordinates(typed.coordinates, featureIndex);
      return;
    case "MultiPolygon":
      if (!Array.isArray(typed.coordinates) || typed.coordinates.length === 0) {
        throw new Error(`Coordenadas GeoJSON no válidas en la entidad ${featureIndex + 1}.`);
      }
      for (const polygon of typed.coordinates) {
        validatePolygonCoordinates(polygon, featureIndex);
      }
      return;
    case "GeometryCollection":
      if (!Array.isArray(typed.geometries)) {
        throw new Error(`GeometryCollection no válida en la entidad ${featureIndex + 1}.`);
      }
      for (const child of typed.geometries) {
        validateGeometry(child, featureIndex, depth + 1);
      }
      return;
    default:
      throw new Error(`Tipo de geometría no compatible en la entidad ${featureIndex + 1}.`);
  }
}
