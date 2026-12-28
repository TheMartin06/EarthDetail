import { describe, expect, it } from "vitest";
import fixtures from "../../fixtures/conformance/geojson-conformance.json";
import { validateFeatureCollection } from "../src/geojson";

describe("cross-runtime GeoJSON conformance fixtures", () => {
  for (const testCase of fixtures.valid) {
    it(`accepts valid fixture: ${testCase.id}`, () => {
      expect(() => validateFeatureCollection(testCase.payload)).not.toThrow();
    });
  }

  for (const testCase of fixtures.invalid) {
    it(`rejects invalid fixture: ${testCase.id}`, () => {
      expect(() => validateFeatureCollection(testCase.payload)).toThrow();
    });
  }
});
