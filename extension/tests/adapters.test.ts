import { describe, expect, it } from "vitest";
import { osmIdAdapter } from "../src/adapters/osm-id-adapter";
import { detectEditorHost, rapidAdapter } from "../src/adapters/rapid-adapter";

describe("editor host adapters (OSM iD and Rapid)", () => {
  it("matches only official HTTPS OpenStreetMap and Rapid origins", () => {
    const adapters = [osmIdAdapter, rapidAdapter];
    expect(detectEditorHost("https://www.openstreetmap.org/edit#map=18/40.2974/-6.3001", adapters)?.id).toBe("osm-id");
    expect(detectEditorHost("https://rapideditor.org/edit#map=18/40.2974/-6.3001", adapters)?.id).toBe("rapid");
    expect(detectEditorHost("http://www.openstreetmap.org/edit", adapters)).toBeNull();
    expect(detectEditorHost("https://www.openstreetmap.org.evil.example/edit", adapters)).toBeNull();
    expect(osmIdAdapter.readOnly).toBe(true);
    expect(rapidAdapter.readOnly).toBe(true);
  });

  it("parses and updates map viewport hashes while preserving other editor parameters", () => {
    const osmUrl = new URL("https://www.openstreetmap.org/edit#background=PNOA&map=17/40.297400/-6.300100");
    expect(osmIdAdapter.parseViewport(osmUrl)).toEqual({ zoom: 17, lat: 40.2974, lon: -6.3001 });
    expect(osmIdAdapter.buildCenterHash(osmUrl, 40.301, -6.295, 19)).toBe(
      "#background=PNOA&map=19/40.301000/-6.295000"
    );

    const rapidUrl = new URL("https://rapideditor.org/edit#datasets=fbRoads&background=Bing");
    expect(rapidAdapter.parseViewport(rapidUrl)).toBeNull();
    expect(rapidAdapter.buildCenterHash(rapidUrl, 40.2974, -6.3001, 20)).toBe(
      "#datasets=fbRoads&background=Bing&map=20/40.297400/-6.300100"
    );
  });
});
