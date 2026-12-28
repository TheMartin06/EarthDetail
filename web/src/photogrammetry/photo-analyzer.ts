import { EARTH_RADIUS_METERS, toRadians } from "../geometry-metrics";
import type { PhotoAssetRecord, Wgs84Bounds } from "../core/types";

export interface PhotoOverlapPair {
  leftId: string;
  rightId: string;
  distanceMeters: number;
  estimatedOverlapRatio: number;
}

export interface PhotogrammetryReadinessReport {
  totalPhotos: number;
  geotaggedPhotos: number;
  withFocalLength: number;
  cameraGroups: Record<string, number>;
  bounds: Wgs84Bounds | null;
  overlapPairs: PhotoOverlapPair[];
  averageBestOverlap: number;
  sfmReadiness: "ready" | "partial" | "insufficient";
  diagnostics: string[];
  cameraGeoJSON: GeoJSON.FeatureCollection;
}

function haversineMeters(lon1: number, lat1: number, lon2: number, lat2: number): number {
  const rLat1 = toRadians(lat1);
  const rLat2 = toRadians(lat2);
  const dLat = rLat2 - rLat1;
  const dLon = toRadians(lon2 - lon1);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(rLat1) * Math.cos(rLat2) * Math.sin(dLon / 2) ** 2;
  return 2 * EARTH_RADIUS_METERS * Math.asin(Math.min(1, Math.sqrt(h)));
}

/**
 * Estimates approximate horizontal ground footprint (width x height in meters)
 * for a nadir-like photo given focal length equivalent (35mm) and height above ground.
 */
export function estimateGroundFootprintMeters(
  focalLength35mm: number | undefined,
  altitudeAglMeters: number
): [number, number] | undefined {
  if (!focalLength35mm || !Number.isFinite(focalLength35mm) || focalLength35mm <= 0) return undefined;
  if (!Number.isFinite(altitudeAglMeters) || altitudeAglMeters <= 0) return undefined;
  const widthM = (36 / focalLength35mm) * altitudeAglMeters;
  const heightM = (24 / focalLength35mm) * altitudeAglMeters;
  return [Number(widthM.toFixed(2)), Number(heightM.toFixed(2))];
}

/**
 * Analyzes an imported photo set for photogrammetry stages 1-2:
 * EXIF/camera consistency, GPS distribution, approximate pairwise overlap,
 * SfM readiness diagnostics, and map-ready WGS84 camera-station GeoJSON.
 */
export function analyzePhotoSet(
  photos: PhotoAssetRecord[],
  assumedAltitudeAglMeters = 50
): PhotogrammetryReadinessReport {
  const cameraGroups: Record<string, number> = {};
  const geotagged: Array<{ photo: PhotoAssetRecord; lon: number; lat: number; footprint: [number, number] }> = [];
  let withFocalLength = 0;

  let minLon = Infinity;
  let minLat = Infinity;
  let maxLon = -Infinity;
  let maxLat = -Infinity;

  for (const photo of photos) {
    const camKey = [photo.exif.make, photo.exif.model].filter(Boolean).join(" ") || "Cámara desconocida";
    cameraGroups[camKey] = (cameraGroups[camKey] ?? 0) + 1;

    const focal35 = photo.exif.focalLength35mm ?? (photo.exif.focalLengthMm ? photo.exif.focalLengthMm * 1.5 : undefined);
    if (photo.exif.focalLengthMm || photo.exif.focalLength35mm) withFocalLength++;

    if (
      typeof photo.exif.gpsLongitude === "number" &&
      typeof photo.exif.gpsLatitude === "number"
    ) {
      const lon = photo.exif.gpsLongitude;
      const lat = photo.exif.gpsLatitude;
      minLon = Math.min(minLon, lon);
      minLat = Math.min(minLat, lat);
      maxLon = Math.max(maxLon, lon);
      maxLat = Math.max(maxLat, lat);
      const footprint = photo.estimatedGroundFootprintMeters ??
        estimateGroundFootprintMeters(focal35 ?? 28, assumedAltitudeAglMeters) ??
        [60, 40];
      geotagged.push({ photo, lon, lat, footprint });
    }
  }

  const overlapPairs: PhotoOverlapPair[] = [];
  const bestOverlapByPhoto = new Map<string, number>();

  for (let i = 0; i < geotagged.length; i++) {
    for (let j = i + 1; j < geotagged.length; j++) {
      const left = geotagged[i];
      const right = geotagged[j];
      const distanceMeters = haversineMeters(left.lon, left.lat, right.lon, right.lat);
      const avgSpan = (left.footprint[0] + right.footprint[0]) / 2;
      const overlap = avgSpan > 0 ? Math.max(0, 1 - distanceMeters / avgSpan) : 0;
      if (overlap > 0.15) {
        overlapPairs.push({
          leftId: left.photo.id,
          rightId: right.photo.id,
          distanceMeters: Number(distanceMeters.toFixed(2)),
          estimatedOverlapRatio: Number(overlap.toFixed(3))
        });
      }
      bestOverlapByPhoto.set(left.photo.id, Math.max(bestOverlapByPhoto.get(left.photo.id) ?? 0, overlap));
      bestOverlapByPhoto.set(right.photo.id, Math.max(bestOverlapByPhoto.get(right.photo.id) ?? 0, overlap));
    }
  }

  const bestValues = [...bestOverlapByPhoto.values()];
  const averageBestOverlap = bestValues.length
    ? Number((bestValues.reduce((sum, v) => sum + v, 0) / bestValues.length).toFixed(3))
    : 0;

  const diagnostics: string[] = [];
  if (photos.length < 3) {
    diagnostics.push("Se necesitan al menos 3 fotografías con solape para iniciar Structure from Motion (SfM).");
  }
  if (geotagged.length < photos.length) {
    diagnostics.push(`${photos.length - geotagged.length} fotografía(s) carecen de coordenadas GPS EXIF (requerirán puntos de control para georreferenciar).`);
  }
  if (withFocalLength < photos.length) {
    diagnostics.push(`${photos.length - withFocalLength} fotografía(s) no declaran distancia focal EXIF.`);
  }
  if (geotagged.length >= 2 && averageBestOverlap < 0.6) {
    diagnostics.push(
      `Solape medio estimado (${Math.round(averageBestOverlap * 100)}%) inferior al 60% recomendado para fotogrametría robusta.`
    );
  }
  if (!diagnostics.length) {
    diagnostics.push("Conjunto preparado para etapas posteriores de extracción de rasgos, emparejamiento y SfM.");
  }

  let sfmReadiness: "ready" | "partial" | "insufficient" = "insufficient";
  if (photos.length >= 3 && (averageBestOverlap >= 0.6 || (geotagged.length === 0 && withFocalLength >= 3))) {
    sfmReadiness = geotagged.length >= 3 ? "ready" : "partial";
  } else if (photos.length >= 3) {
    sfmReadiness = "partial";
  }

  const cameraGeoJSON: GeoJSON.FeatureCollection = {
    type: "FeatureCollection",
    features: geotagged.map(({ photo, lon, lat, footprint }) => ({
      type: "Feature",
      id: photo.id,
      geometry: {
        type: "Point",
        coordinates: photo.exif.gpsAltitudeMeters !== undefined
          ? [lon, lat, photo.exif.gpsAltitudeMeters]
          : [lon, lat]
      },
      properties: {
        label: photo.filename,
        class: "camera_station",
        make: photo.exif.make ?? null,
        model: photo.exif.model ?? null,
        focalLengthMm: photo.exif.focalLengthMm ?? null,
        dateTimeOriginal: photo.exif.dateTimeOriginal ?? null,
        estimatedFootprintMeters: footprint,
        sha256: photo.sha256
      }
    }))
  };

  const bounds: Wgs84Bounds | null = geotagged.length
    ? [
        minLon,
        minLat,
        maxLon === minLon ? minLon + 0.0005 : maxLon,
        maxLat === minLat ? minLat + 0.0005 : maxLat
      ]
    : null;

  return {
    totalPhotos: photos.length,
    geotaggedPhotos: geotagged.length,
    withFocalLength,
    cameraGroups,
    bounds,
    overlapPairs,
    averageBestOverlap,
    sfmReadiness,
    diagnostics,
    cameraGeoJSON
  };
}
