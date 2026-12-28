import { validateFeatureCollection } from "./geojson";

interface ImportRequest { id: number; file: File }
interface ImportSuccess { id: number; ok: true; data: GeoJSON.FeatureCollection; featureCount: number }
interface ImportFailure { id: number; ok: false; error: string }

self.addEventListener("message", async (event: MessageEvent<ImportRequest>) => {
  const { id, file } = event.data;
  try {
    const text = await file.text();
    const parsed: unknown = JSON.parse(text);
    const data = validateFeatureCollection(parsed);
    const response: ImportSuccess = { id, ok: true, data, featureCount: data.features.length };
    self.postMessage(response);
  } catch (error) {
    const response: ImportFailure = {
      id,
      ok: false,
      error: error instanceof Error ? error.message : "No se pudo procesar el archivo GeoJSON."
    };
    self.postMessage(response);
  }
});
