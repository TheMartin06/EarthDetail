import { describe, expect, it } from "vitest";
import { canonicalJson, sha256Hex } from "../src/core/hash";
import { createDefaultAzabalProject, validateSafeIdentifier, validateWgs84Bounds } from "../src/core/types";
import { createBinaryAssetStore } from "../src/storage/opfs-store";
import { detectHardwareProfile } from "../src/core/hardware";

describe("P1 core utilities: hashing, bounds, OPFS fallback, hardware", () => {
  it("computes standard SHA-256 digests and deterministic canonical JSON", async () => {
    const digest = await sha256Hex("EarthDetail");
    expect(digest).toMatch(/^[0-9a-f]{64}$/);
    expect(await sha256Hex(new TextEncoder().encode("EarthDetail"))).toBe(digest);
    expect(canonicalJson({ b: 1, a: 2 })).toBe('{"a":2,"b":1}');
  });

  it("validates safe identifiers and WGS84 bounding boxes", () => {
    expect(validateSafeIdentifier("azabal-core", "zoneId")).toBe("azabal-core");
    expect(() => validateSafeIdentifier("../escape", "zoneId")).toThrow(/identificador seguro/);
    expect(validateWgs84Bounds([-6.31, 40.29, -6.29, 40.31])).toEqual([-6.31, 40.29, -6.29, 40.31]);
    expect(() => validateWgs84Bounds([-6.29, 40.29, -6.31, 40.31])).toThrow(/ancho y alto positivos/);
    expect(() => validateWgs84Bounds([Number.NaN, 40, -6, 41])).toThrow(/finitos/);
    const pilot = createDefaultAzabalProject(1000);
    expect(pilot.zones[0].zoneId).toBe("azabal-core");
  });

  it("enforces immutability and path safety in binary asset store", async () => {
    const store = createBinaryAssetStore();
    const payload = new Uint8Array([1, 2, 3, 4]);
    await store.put("raw-osm-1.json", payload);
    expect(await store.get("raw-osm-1.json")).toEqual(payload);
    await expect(store.put("raw-osm-1.json", payload)).rejects.toThrow(/no se sobrescribirá/);
    await expect(store.put("../bad.bin", payload)).rejects.toThrow(/identificador seguro/);
    expect(await store.listKeys()).toContain("raw-osm-1.json");
    await store.delete("raw-osm-1.json");
    expect(await store.get("raw-osm-1.json")).toBeNull();
  });

  it("reports honest runtime hardware capabilities without throwing in headless test environment", async () => {
    const profile = await detectHardwareProfile();
    expect(profile.recommendedConcurrency).toBeGreaterThanOrEqual(1);
    expect(typeof profile.webAssembly).toBe("boolean");
    expect(typeof profile.webgpu.adapterAvailable).toBe("boolean");
  });
});
