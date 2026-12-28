import { describe, expect, it } from "vitest";
import { parseJpegExif } from "../src/photogrammetry/exif-parser";
import { analyzePhotoSet, estimateGroundFootprintMeters } from "../src/photogrammetry/photo-analyzer";
import type { PhotoAssetRecord } from "../src/core/types";

/**
 * Builds a minimal standards-compliant binary JPEG with SOF0 dimensions and
 * an APP1 Little-Endian TIFF/EXIF block containing Make, Model, FocalLength,
 * DateTimeOriginal, and WGS84 GPS coordinates (Azabal, Spain: 40°17'51"N, 6°18'00"W).
 */
function buildSyntheticExifJpeg(): Uint8Array {
  const bytes: number[] = [];
  const pushU16BE = (v: number) => bytes.push((v >> 8) & 0xff, v & 0xff);
  const pushU16LE = (v: number) => bytes.push(v & 0xff, (v >> 8) & 0xff);
  const pushU32LE = (v: number) => bytes.push(v & 0xff, (v >> 8) & 0xff, (v >> 16) & 0xff, (v >> 24) & 0xff);
  const pushAscii = (s: string) => {
    for (let i = 0; i < s.length; i++) bytes.push(s.charCodeAt(i));
    bytes.push(0);
  };

  // Build TIFF payload separately first
  const tiff: number[] = [];
  const tU16 = (v: number) => tiff.push(v & 0xff, (v >> 8) & 0xff);
  const tU32 = (v: number) => tiff.push(v & 0xff, (v >> 8) & 0xff, (v >> 16) & 0xff, (v >> 24) & 0xff);
  const tAscii = (s: string) => {
    for (let i = 0; i < s.length; i++) tiff.push(s.charCodeAt(i));
    tiff.push(0);
  };
  const writeEntry = (tag: number, type: number, count: number, valOrOffset: number) => {
    tU16(tag);
    tU16(type);
    tU32(count);
    tU32(valOrOffset);
  };

  // Header (8 bytes): "II", 42, IFD0 offset = 8
  tiff.push(0x49, 0x49);
  tU16(42);
  tU32(8);

  // IFD0 at offset 8: 4 entries -> 2 + 4*12 + 4 = 54 bytes -> ends at 62
  const makeOffset = 62; // "DJI\0" (4 bytes)
  const modelOffset = 66; // "Mini4Pro\0" (9 bytes) -> ends at 75, pad to 76
  const exifIfdOffset = 76; // 2 entries -> 2 + 24 + 4 = 30 -> ends at 106
  const focalValOffset = 106; // 8 bytes -> ends at 114
  const dateOffset = 114; // "2026:12:28 12:00:00\0" (20 bytes) -> ends at 134
  const gpsIfdOffset = 134; // 5 entries -> 2 + 60 + 4 = 66 -> ends at 200
  const latValOffset = 200; // 24 bytes -> ends at 224
  const lonValOffset = 224; // 24 bytes -> ends at 248
  const altValOffset = 248; // 8 bytes -> ends at 256

  tU16(4);
  writeEntry(0x010f, 2, 4, makeOffset); // Make = "DJI\0" (fits in 4 bytes, let's put inline for <=4!)
  // Wait: if count*size <= 4, reader reads inline from entry+8! So let's use "Canon\0" (6 bytes) at makeOffset!
  tiff.length = 8; // reset IFD0
  const makeStr = "Canon"; // 6 bytes with NUL -> 62..68
  const modelStr = "EOS-R7"; // 7 bytes with NUL -> 68..75 -> pad 1 byte to 76
  tU16(4);
  writeEntry(0x010f, 2, makeStr.length + 1, makeOffset);
  writeEntry(0x0110, 2, modelStr.length + 1, 68);
  writeEntry(0x8769, 4, 1, exifIfdOffset);
  writeEntry(0x8825, 4, 1, gpsIfdOffset);
  tU32(0); // next IFD

  tAscii(makeStr); // 62..68
  tAscii(modelStr); // 68..75
  tiff.push(0); // pad to 76

  // Exif SubIFD at 76: 2 entries (FocalLength, DateTimeOriginal)
  tU16(2);
  writeEntry(0x920a, 5, 1, focalValOffset);
  writeEntry(0x9003, 2, 20, dateOffset);
  tU32(0);

  // FocalLength = 24/1 mm at 106
  tU32(24);
  tU32(1);
  // DateTimeOriginal at 114
  tAscii("2026:12:28 12:00:00");

  // GPS IFD at 134: 5 entries
  tU16(5);
  // LatRef "N\0" inline (ASCII len 2 <= 4)
  tU16(0x0001); tU16(2); tU32(2); tiff.push(0x4e, 0x00, 0x00, 0x00);
  writeEntry(0x0002, 5, 3, latValOffset);
  // LonRef "W\0" inline
  tU16(0x0003); tU16(2); tU32(2); tiff.push(0x57, 0x00, 0x00, 0x00);
  writeEntry(0x0004, 5, 3, lonValOffset);
  writeEntry(0x0006, 5, 1, altValOffset);
  tU32(0);

  // Lat = 40° 17' 51" N
  tU32(40); tU32(1); tU32(17); tU32(1); tU32(51); tU32(1);
  // Lon = 6° 18' 0" W
  tU32(6); tU32(1); tU32(18); tU32(1); tU32(0); tU32(1);
  // Alt = 425 m
  tU32(425); tU32(1);

  // Assemble JPEG
  pushU16BE(0xffd8); // SOI
  // APP1 segment
  pushU16BE(0xffe1);
  pushU16BE(2 + 6 + tiff.length);
  pushAscii("Exif");
  bytes.push(0); // Exif\0\0 (6 bytes)
  bytes.push(...tiff);
  // SOF0 segment (4000 x 3000)
  pushU16BE(0xffc0);
  pushU16BE(11);
  bytes.push(8); // precision
  pushU16BE(3000); // height
  pushU16BE(4000); // width
  bytes.push(3, 1, 0x11, 0);
  // EOI
  pushU16BE(0xffd9);
  void pushU16LE;
  void pushU32LE;
  void modelOffset;
  return new Uint8Array(bytes);
}

describe("Photogrammetry Stages 1-2: binary EXIF parser and photo-set analyzer", () => {
  it("parses camera metadata, focal length, dimensions, and WGS84 GPS from real binary JPEG EXIF", () => {
    const jpeg = buildSyntheticExifJpeg();
    const exif = parseJpegExif(jpeg);
    expect(exif.make).toBe("Canon");
    expect(exif.model).toBe("EOS-R7");
    expect(exif.focalLengthMm).toBe(24);
    expect(exif.dateTimeOriginal).toBe("2026:12:28 12:00:00");
    expect(exif.imageWidth).toBe(4000);
    expect(exif.imageHeight).toBe(3000);
    expect(exif.gpsLatitude).toBeCloseTo(40.2975, 4);
    expect(exif.gpsLongitude).toBeCloseTo(-6.3, 4);
    expect(exif.gpsAltitudeMeters).toBe(425);
  });

  it("handles non-JPEG or truncated binaries safely without throwing", () => {
    expect(parseJpegExif(new Uint8Array([0, 1, 2, 3]))).toEqual({});
    expect(parseJpegExif(new Uint8Array([0xff, 0xd8, 0xff, 0xe1, 0x00, 0x04]))).toEqual({});
  });

  it("computes ground footprints, pairwise overlap, SfM readiness, and camera GeoJSON", () => {
    const footprint = estimateGroundFootprintMeters(28, 50);
    expect(footprint).toBeDefined();
    expect(footprint![0]).toBeGreaterThan(60);

    const makePhoto = (id: string, lon: number, lat: number): PhotoAssetRecord => ({
      id,
      projectId: "azabal-pilot",
      filename: `${id}.jpg`,
      mimeType: "image/jpeg",
      sizeBytes: 2_000_000,
      sha256: "b".repeat(64),
      exif: {
        make: "DJI",
        model: "Mini 4 Pro",
        focalLength35mm: 24,
        gpsLongitude: lon,
        gpsLatitude: lat,
        gpsAltitudeMeters: 450
      },
      hasGps: true,
      warnings: [],
      importedAt: "2026-12-28T12:00:00Z"
    });

    const photos = [
      makePhoto("img-1", -6.3000, 40.2974),
      makePhoto("img-2", -6.2998, 40.2974),
      makePhoto("img-3", -6.2996, 40.2974)
    ];

    const report = analyzePhotoSet(photos, 50);
    expect(report.totalPhotos).toBe(3);
    expect(report.geotaggedPhotos).toBe(3);
    expect(report.overlapPairs.length).toBeGreaterThanOrEqual(2);
    expect(report.averageBestOverlap).toBeGreaterThan(0.6);
    expect(report.sfmReadiness).toBe("ready");
    expect(report.cameraGeoJSON.features).toHaveLength(3);
    expect(report.bounds).not.toBeNull();
  });
});
