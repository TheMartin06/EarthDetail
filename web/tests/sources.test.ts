import { describe, expect, it } from "vitest";
import { inspectPnoaCapabilities, PNOA_PRESETS } from "../src/sources/pnoa-wms";
import { buildOverpassQuery, overpassToGeoJSON, queryOverpassOsm, type OverpassResponse } from "../src/sources/osm-overpass";
import {
  buildCatastroWgs84GetFeatureUrl,
  inferSpanishUtmEpsg,
  inspectCatastroForBounds
} from "../src/sources/catastro-wfs";
import { discoverOvertureForBounds } from "../src/sources/overture-stac";
import { normalizeSemanticCategory } from "../src/core/semantic-normalize";

const AZABAL: [number, number, number, number] = [-6.306, 40.294, -6.294, 40.301];

describe("P2 browser source adapters", () => {
  it("exposes PNOA WMS presets and rejects DTD XML in GetCapabilities", async () => {
    expect(PNOA_PRESETS.length).toBeGreaterThanOrEqual(2);
    const dtdFetch = (async () =>
      new Response('<!DOCTYPE foo [<!ENTITY xxe "bad">]><WMS_Capabilities/>', { status: 200 })
    ) as unknown as typeof fetch;
    const rejected = await inspectPnoaCapabilities(PNOA_PRESETS[0].wmsConfig.endpoint, dtdFetch);
    expect(rejected.ok).toBe(false);
    expect(rejected.error).toMatch(/DTD\/ENTITY/);

    const okFetch = (async () =>
      new Response("<WMS_Capabilities><Layer><Name>OI.OrthoimageCoverage</Name></Layer></WMS_Capabilities>", { status: 200 })
    ) as unknown as typeof fetch;
    const valid = await inspectPnoaCapabilities(PNOA_PRESETS[0].wmsConfig.endpoint, okFetch);
    expect(valid.ok).toBe(true);
    expect(valid.layerNames).toEqual(["OI.OrthoimageCoverage"]);
  });

  it("converts Overpass JSON into valid RFC 7946 GeoJSON and surfaces remark warnings", async () => {
    const query = buildOverpassQuery(AZABAL);
    expect(query).toContain("nwr[building]");
    expect(() => buildOverpassQuery([-7, 40, -6, 41])).toThrow(/límite seguro/);

    const overpassPayload: OverpassResponse = {
      osm3s: { timestamp_osm_base: "2026-12-28T10:00:00Z" },
      remark: "runtime error: Query timed out",
      elements: [
        {
          type: "way" as const,
          id: 101,
          tags: { building: "house" },
          geometry: [
            { lon: -6.301, lat: 40.297 },
            { lon: -6.300, lat: 40.297 },
            { lon: -6.300, lat: 40.298 },
            { lon: -6.301, lat: 40.298 },
            { lon: -6.301, lat: 40.297 }
          ]
        },
        {
          type: "way" as const,
          id: 102,
          tags: { highway: "residential" },
          geometry: [
            { lon: -6.302, lat: 40.297 },
            { lon: -6.299, lat: 40.297 }
          ]
        }
      ]
    };

    const geojson = overpassToGeoJSON(overpassPayload);
    expect(geojson.features).toHaveLength(2);
    expect(geojson.features[0].geometry?.type).toBe("Polygon");
    expect(geojson.features[1].geometry?.type).toBe("LineString");

    const mockFetch = (async () =>
      new Response(JSON.stringify(overpassPayload), { status: 200 })
    ) as unknown as typeof fetch;
    const acquired = await queryOverpassOsm(AZABAL, { fetchImpl: mockFetch });
    expect(acquired.counts.buildings).toBe(1);
    expect(acquired.counts.roads).toBe(1);
    expect(acquired.rawSha256).toMatch(/^[0-9a-f]{64}$/);
    expect(acquired.remarkWarning).toContain("Query timed out");
  });

  it("supports Spanish UTM zones including Canary Islands and reports Catastro CORS cleanly", async () => {
    expect(inferSpanishUtmEpsg(AZABAL)).toBe(25829);
    expect(inferSpanishUtmEpsg([-3.71, 40.41, -3.69, 40.42])).toBe(25830);
    expect(inferSpanishUtmEpsg([2.15, 41.38, 2.17, 41.39])).toBe(25831);
    expect(inferSpanishUtmEpsg([-16.26, 28.46, -16.24, 28.47])).toBe(4083);

    const wfsUrl = buildCatastroWgs84GetFeatureUrl("buildings", AZABAL);
    expect(wfsUrl).toContain("BU.BUILDING");
    expect(() => buildCatastroWgs84GetFeatureUrl("buildings", [-6.4, 40.2, -6.2, 40.4])).toThrow(/4 km²/);

    const corsFetch = (async () => {
      throw new TypeError("Failed to fetch");
    }) as unknown as typeof fetch;
    const result = await inspectCatastroForBounds("buildings", AZABAL, corsFetch);
    expect(result.ok).toBe(false);
    expect(result.corsBlocked).toBe(true);
    expect(result.boundedGetFeatureUrl).toContain("wfsBU.aspx");
  });

  it("discovers official Overture STAC release and rejects invalid release identifiers", async () => {
    const okFetch = (async () =>
      new Response(JSON.stringify({ latest: "2026-12-18.0" }), { status: 200 })
    ) as unknown as typeof fetch;
    const info = await discoverOvertureForBounds(AZABAL, "building", okFetch);
    expect(info.ok).toBe(true);
    expect(info.releaseId).toBe("2026-12-18.0");
    expect(info.withinLocalLimit).toBe(true);

    const badFetch = (async () =>
      new Response(JSON.stringify({ latest: "../escape" }), { status: 200 })
    ) as unknown as typeof fetch;
    const invalid = await discoverOvertureForBounds(AZABAL, "building", badFetch);
    expect(invalid.ok).toBe(false);
  });

  it("normalizes semantic categories across OSM, Catastro, and Overture", () => {
    expect(normalizeSemanticCategory({ building: "house" })).toBe("building");
    expect(normalizeSemanticCategory({ building: "yes" })).toBe("building");
    expect(normalizeSemanticCategory({ currentUse: "1_residential" })).toBe("building");
    expect(normalizeSemanticCategory({ class: "building" })).toBe("building");
    expect(normalizeSemanticCategory({ highway: "footway" })).toBe("path");
    expect(normalizeSemanticCategory({ highway: "secondary" })).toBe("road");
    expect(normalizeSemanticCategory({ nationalCadastralReference: "10051A00100001" })).toBe("parcel");
  });
});
