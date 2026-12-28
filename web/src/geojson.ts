export function validateFeatureCollection(value: unknown): GeoJSON.FeatureCollection {
  if (!value || typeof value !== "object") throw new Error("El archivo no contiene un objeto GeoJSON.");
  const collection = value as Partial<GeoJSON.FeatureCollection>;
  if (collection.type !== "FeatureCollection" || !Array.isArray(collection.features)) {
    throw new Error("Se esperaba un GeoJSON FeatureCollection.");
  }

  for (const [featureIndex, feature] of collection.features.entries()) {
    if (!feature || feature.type !== "Feature") throw new Error(`La entidad ${featureIndex + 1} no es una Feature válida.`);
    if (feature.properties !== null && typeof feature.properties !== "object") {
      throw new Error(`Las propiedades de la entidad ${featureIndex + 1} no son válidas.`);
    }
    if (feature.geometry !== null) validateGeometry(feature.geometry, featureIndex);
  }
  return collection as GeoJSON.FeatureCollection;
}

function validateGeometry(geometry: GeoJSON.Geometry, featureIndex: number): void {
  const visit = (value: unknown): void => {
    if (!Array.isArray(value)) return;
    if (value.length >= 2 && typeof value[0] === "number" && typeof value[1] === "number") {
      const [longitude, latitude] = value;
      if (!Number.isFinite(longitude) || !Number.isFinite(latitude) ||
          longitude < -180 || longitude > 180 || latitude < -90 || latitude > 90) {
        throw new Error(`Coordenadas fuera de WGS84 en la entidad ${featureIndex + 1}.`);
      }
      return;
    }
    for (const child of value) visit(child);
  };

  if (geometry.type === "GeometryCollection") {
    for (const child of geometry.geometries) validateGeometry(child, featureIndex);
  } else {
    visit(geometry.coordinates);
  }
}
