import { compareFeatureCollections, type ComparisonOptions, type FeatureComparison } from "./feature-comparison";

interface CompareRequest {
  id: number | string;
  source: GeoJSON.FeatureCollection;
  target: GeoJSON.FeatureCollection;
  options?: ComparisonOptions;
}

self.addEventListener("message", (event: MessageEvent<CompareRequest>) => {
  const { id, source, target, options } = event.data;
  try {
    const result: FeatureComparison = compareFeatureCollections(source, target, options);
    self.postMessage({ id, ok: true, result });
  } catch (error) {
    self.postMessage({
      id,
      ok: false,
      error: error instanceof Error ? error.message : "No se pudieron comparar las capas."
    });
  }
});
