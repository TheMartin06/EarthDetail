import type { FeatureComparison } from "./feature-comparison";

export interface ComparisonExportOptions {
  sourceName?: string;
  targetName?: string;
  generatedAt?: string;
}

export function buildDiscrepancyCollection(
  source: GeoJSON.FeatureCollection,
  target: GeoJSON.FeatureCollection,
  comparison: FeatureComparison,
  options: ComparisonExportOptions = {}
): GeoJSON.FeatureCollection {
  const generatedAt = options.generatedAt ?? new Date().toISOString();
  const sourceOnlySet = new Set(comparison.sourceOnly);
  const features: GeoJSON.Feature[] = [];

  for (const index of comparison.sourceOnly) {
    const feature = source.features[index];
    if (!feature) continue;
    features.push({
      ...feature,
      properties: {
        ...(feature.properties ?? {}),
        _earthdetail: {
          status: "source_only",
          source: options.sourceName ?? "source",
          comparedAgainst: options.targetName ?? "target",
          generatedAt
        }
      }
    });
  }

  for (const index of comparison.targetOnly) {
    const feature = target.features[index];
    if (!feature) continue;
    features.push({
      ...feature,
      properties: {
        ...(feature.properties ?? {}),
        _earthdetail: {
          status: "target_only",
          source: options.targetName ?? "target",
          comparedAgainst: options.sourceName ?? "source",
          generatedAt
        }
      }
    });
  }

  for (const index of comparison.ambiguousSource) {
    const feature = source.features[index];
    if (!feature || sourceOnlySet.has(index)) continue;
    features.push({
      ...feature,
      properties: {
        ...(feature.properties ?? {}),
        _earthdetail: {
          status: "ambiguous_match",
          source: options.sourceName ?? "source",
          comparedAgainst: options.targetName ?? "target",
          generatedAt
        }
      }
    });
  }

  return { type: "FeatureCollection", features };
}
