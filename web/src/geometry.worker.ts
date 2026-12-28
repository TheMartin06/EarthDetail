import { measureGeometry, type GeometryMetrics } from "./geometry-metrics";

interface AnalyzeRequest { type: "start"; id: string; data: GeoJSON.FeatureCollection; chunkSize?: number }
interface CancelRequest { type: "cancel"; id: string }
type WorkerRequest = AnalyzeRequest | CancelRequest;

const cancelled = new Set<string>();

self.addEventListener("message", (event: MessageEvent<WorkerRequest>) => {
  const message = event.data;
  if (message.type === "cancel") {
    cancelled.add(message.id);
    return;
  }
  void analyze(message);
});

async function analyze(message: AnalyzeRequest): Promise<void> {
  const { id, data } = message;
  const features = data.features;
  const chunkSize = Math.max(50, Math.min(message.chunkSize ?? 500, 5000));
  const counts: Record<string, number> = {};\n  const metrics: GeometryMetrics = { lengthMeters: 0, areaSquareMeters: 0, vertexCount: 0 };
  try {
    for (let start = 0; start < features.length; start += chunkSize) {
      if (cancelled.has(id)) {
        self.postMessage({ type: "cancelled", id });
        return;
      }
      const end = Math.min(start + chunkSize, features.length);
      for (let index = start; index < end; index++) {
        const geometry = features[index].geometry;
        const type = geometry?.type ?? "Null";
        counts[type] = (counts[type] ?? 0) + 1;\n        const measured = measureGeometry(geometry);\n        metrics.lengthMeters += measured.lengthMeters;\n        metrics.areaSquareMeters += measured.areaSquareMeters;\n        metrics.vertexCount += measured.vertexCount;
      }
      self.postMessage({
        type: "progress",
        id,
        progress: Math.round(end / Math.max(features.length, 1) * 100),
        stage: `Analizando entidades ${end}/${features.length}`
      });
      await new Promise<void>(resolve => setTimeout(resolve, 0));
    }
    if (!cancelled.has(id)) self.postMessage({
      type: "completed", id, result: { featureCount: features.length, geometryTypes: counts, metrics }
    });
    else self.postMessage({ type: "cancelled", id });
  } catch (error) {
    self.postMessage({ type: "failed", id, error: error instanceof Error ? error.message : "Error de análisis geométrico." });
  } finally {
    cancelled.delete(id);
  }
}
