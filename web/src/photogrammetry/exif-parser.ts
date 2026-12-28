import type { PhotoExifMetadata } from "../core/types";

const MAX_IFD_ENTRIES = 256;

function readAscii(view: DataView, offset: number, length: number): string {
  const end = Math.min(view.byteLength, offset + length);
  let out = "";
  for (let i = offset; i < end; i++) {
    const code = view.getUint8(i);
    if (code === 0) break;
    out += String.fromCharCode(code);
  }
  return out.trim();
}

function readRational(view: DataView, offset: number, littleEndian: boolean, signed = false): number | undefined {
  if (offset < 0 || offset + 8 > view.byteLength) return undefined;
  const num = signed ? view.getInt32(offset, littleEndian) : view.getUint32(offset, littleEndian);
  const den = signed ? view.getInt32(offset + 4, littleEndian) : view.getUint32(offset + 4, littleEndian);
  if (den === 0) return undefined;
  const value = num / den;
  return Number.isFinite(value) ? value : undefined;
}

function readTagValueOffset(
  view: DataView,
  entryOffset: number,
  tiffStart: number,
  typeSize: number,
  count: number,
  littleEndian: boolean
): number {
  const byteSize = typeSize * count;
  if (byteSize <= 4) {
    return entryOffset + 8;
  }
  return tiffStart + view.getUint32(entryOffset + 8, littleEndian);
}

function typeByteSize(tagType: number): number {
  switch (tagType) {
    case 1: // BYTE
    case 2: // ASCII
    case 7: // UNDEFINED
      return 1;
    case 3: // SHORT
      return 2;
    case 4: // LONG
    case 9: // SLONG
      return 4;
    case 5: // RATIONAL
    case 10: // SRATIONAL
      return 8;
    default:
      return 0;
  }
}

function readShortOrLong(view: DataView, entryOffset: number, tagType: number, littleEndian: boolean): number | undefined {
  if (tagType === 3) return view.getUint16(entryOffset + 8, littleEndian);
  if (tagType === 4) return view.getUint32(entryOffset + 8, littleEndian);
  return undefined;
}

function parseGpsIfd(view: DataView, ifdOffset: number, tiffStart: number, littleEndian: boolean): Partial<PhotoExifMetadata> {
  if (ifdOffset < tiffStart || ifdOffset + 2 > view.byteLength) return {};
  const count = Math.min(MAX_IFD_ENTRIES, view.getUint16(ifdOffset, littleEndian));
  let latRef = "N";
  let lonRef = "E";
  let latDms: [number, number, number] | null = null;
  let lonDms: [number, number, number] | null = null;
  let altRef = 0;
  let altitude: number | undefined;

  for (let i = 0; i < count; i++) {
    const entry = ifdOffset + 2 + i * 12;
    if (entry + 12 > view.byteLength) break;
    const tag = view.getUint16(entry, littleEndian);
    const tagType = view.getUint16(entry + 2, littleEndian);
    const valCount = view.getUint32(entry + 4, littleEndian);
    const size = typeByteSize(tagType);
    if (!size) continue;
    const valueOffset = readTagValueOffset(view, entry, tiffStart, size, valCount, littleEndian);
    if (valueOffset < tiffStart || valueOffset >= view.byteLength) continue;

    if (tag === 0x0001 && tagType === 2) {
      latRef = readAscii(view, valueOffset, valCount).toUpperCase() || "N";
    } else if (tag === 0x0002 && tagType === 5 && valCount >= 3) {
      const d = readRational(view, valueOffset, littleEndian);
      const m = readRational(view, valueOffset + 8, littleEndian);
      const s = readRational(view, valueOffset + 16, littleEndian);
      if (d !== undefined && m !== undefined && s !== undefined) latDms = [d, m, s];
    } else if (tag === 0x0003 && tagType === 2) {
      lonRef = readAscii(view, valueOffset, valCount).toUpperCase() || "E";
    } else if (tag === 0x0004 && tagType === 5 && valCount >= 3) {
      const d = readRational(view, valueOffset, littleEndian);
      const m = readRational(view, valueOffset + 8, littleEndian);
      const s = readRational(view, valueOffset + 16, littleEndian);
      if (d !== undefined && m !== undefined && s !== undefined) lonDms = [d, m, s];
    } else if (tag === 0x0005 && tagType === 1) {
      altRef = view.getUint8(valueOffset);
    } else if (tag === 0x0006 && tagType === 5) {
      altitude = readRational(view, valueOffset, littleEndian);
    }
  }

  const out: Partial<PhotoExifMetadata> = {};
  if (latDms) {
    const decimal = (latDms[0] + latDms[1] / 60 + latDms[2] / 3600) * (latRef === "S" ? -1 : 1);
    if (Number.isFinite(decimal) && decimal >= -90 && decimal <= 90) out.gpsLatitude = decimal;
  }
  if (lonDms) {
    const decimal = (lonDms[0] + lonDms[1] / 60 + lonDms[2] / 3600) * (lonRef === "W" ? -1 : 1);
    if (Number.isFinite(decimal) && decimal >= -180 && decimal <= 180) out.gpsLongitude = decimal;
  }
  if (altitude !== undefined) {
    out.gpsAltitudeMeters = altRef === 1 ? -altitude : altitude;
  }
  return out;
}

function parseExifSubIfd(view: DataView, ifdOffset: number, tiffStart: number, littleEndian: boolean): Partial<PhotoExifMetadata> {
  if (ifdOffset < tiffStart || ifdOffset + 2 > view.byteLength) return {};
  const count = Math.min(MAX_IFD_ENTRIES, view.getUint16(ifdOffset, littleEndian));
  const out: Partial<PhotoExifMetadata> = {};

  for (let i = 0; i < count; i++) {
    const entry = ifdOffset + 2 + i * 12;
    if (entry + 12 > view.byteLength) break;
    const tag = view.getUint16(entry, littleEndian);
    const tagType = view.getUint16(entry + 2, littleEndian);
    const valCount = view.getUint32(entry + 4, littleEndian);
    const size = typeByteSize(tagType);
    if (!size) continue;
    const valueOffset = readTagValueOffset(view, entry, tiffStart, size, valCount, littleEndian);
    if (valueOffset < tiffStart || valueOffset >= view.byteLength) continue;

    if (tag === 0x9003 && tagType === 2) {
      const value = readAscii(view, valueOffset, valCount);
      if (value) out.dateTimeOriginal = value;
    } else if (tag === 0x920a && tagType === 5) {
      const focal = readRational(view, valueOffset, littleEndian);
      if (focal !== undefined && focal > 0) out.focalLengthMm = focal;
    } else if (tag === 0xa405 && tagType === 3) {
      const focal35 = view.getUint16(valueOffset, littleEndian);
      if (focal35 > 0) out.focalLength35mm = focal35;
    } else if (tag === 0xa002) {
      const width = readShortOrLong(view, entry, tagType, littleEndian);
      if (width && width > 0) out.imageWidth = width;
    } else if (tag === 0xa003) {
      const height = readShortOrLong(view, entry, tagType, littleEndian);
      if (height && height > 0) out.imageHeight = height;
    }
  }
  return out;
}

/**
 * Pure-TypeScript binary JPEG/EXIF/GPS parser.
 * Extracts camera make/model, focal length, capture timestamp, dimensions,
 * orientation, and WGS84 GPS coordinates directly from raw JPEG bytes in browser.
 */
export function parseJpegExif(buffer: ArrayBuffer | Uint8Array): PhotoExifMetadata {
  const bytes = buffer instanceof Uint8Array ? buffer : new Uint8Array(buffer);
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const metadata: PhotoExifMetadata = {};

  if (view.byteLength < 4 || view.getUint16(0, false) !== 0xffd8) {
    return metadata;
  }

  let offset = 2;
  while (offset + 4 <= view.byteLength) {
    if (view.getUint8(offset) !== 0xff) break;
    while (offset < view.byteLength && view.getUint8(offset) === 0xff) offset++;
    if (offset >= view.byteLength) break;
    const marker = view.getUint8(offset++);
    if (marker === 0xd9 || marker === 0xda) break; // EOI or SOS
    if (offset + 2 > view.byteLength) break;
    const segmentLength = view.getUint16(offset, false);
    if (segmentLength < 2 || offset + segmentLength > view.byteLength) break;

    // SOF0 / SOF2 image dimensions
    if ((marker === 0xc0 || marker === 0xc2) && segmentLength >= 7) {
      const height = view.getUint16(offset + 3, false);
      const width = view.getUint16(offset + 5, false);
      if (width > 0) metadata.imageWidth = width;
      if (height > 0) metadata.imageHeight = height;
    }

    // APP1 Exif header
    if (marker === 0xe1 && segmentLength >= 14) {
      const header = readAscii(view, offset + 2, 6);
      if (header === "Exif") {
        const tiffStart = offset + 8;
        if (tiffStart + 8 <= view.byteLength) {
          const byteOrder = view.getUint16(tiffStart, false);
          const littleEndian = byteOrder === 0x4949;
          if (littleEndian || byteOrder === 0x4d4d) {
            const magic = view.getUint16(tiffStart + 2, littleEndian);
            if (magic === 42) {
              const firstIfdOffset = tiffStart + view.getUint32(tiffStart + 4, littleEndian);
              if (firstIfdOffset >= tiffStart && firstIfdOffset + 2 <= view.byteLength) {
                const count = Math.min(MAX_IFD_ENTRIES, view.getUint16(firstIfdOffset, littleEndian));
                let exifPtr = 0;
                let gpsPtr = 0;
                for (let i = 0; i < count; i++) {
                  const entry = firstIfdOffset + 2 + i * 12;
                  if (entry + 12 > view.byteLength) break;
                  const tag = view.getUint16(entry, littleEndian);
                  const tagType = view.getUint16(entry + 2, littleEndian);
                  const valCount = view.getUint32(entry + 4, littleEndian);
                  const size = typeByteSize(tagType);
                  if (!size) continue;
                  const valueOffset = readTagValueOffset(view, entry, tiffStart, size, valCount, littleEndian);
                  if (valueOffset < tiffStart || valueOffset >= view.byteLength) continue;

                  if (tag === 0x010f && tagType === 2) {
                    const make = readAscii(view, valueOffset, valCount);
                    if (make) metadata.make = make;
                  } else if (tag === 0x0110 && tagType === 2) {
                    const model = readAscii(view, valueOffset, valCount);
                    if (model) metadata.model = model;
                  } else if (tag === 0x0112 && tagType === 3) {
                    metadata.orientation = view.getUint16(valueOffset, littleEndian);
                  } else if (tag === 0x8769 && tagType === 4) {
                    exifPtr = view.getUint32(entry + 8, littleEndian);
                  } else if (tag === 0x8825 && tagType === 4) {
                    gpsPtr = view.getUint32(entry + 8, littleEndian);
                  }
                }
                if (exifPtr > 0) {
                  Object.assign(metadata, parseExifSubIfd(view, tiffStart + exifPtr, tiffStart, littleEndian));
                }
                if (gpsPtr > 0) {
                  Object.assign(metadata, parseGpsIfd(view, tiffStart + gpsPtr, tiffStart, littleEndian));
                }
              }
            }
          }
        }
      }
    }

    offset += segmentLength;
  }

  return metadata;
}
