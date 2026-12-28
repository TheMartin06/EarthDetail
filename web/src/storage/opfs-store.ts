import { validateSafeIdentifier } from "../core/types";

const ASSET_DIR = "earthdetail-raw-assets";

export interface BinaryAssetStore {
  readonly backend: "opfs" | "memory-fallback";
  put(key: string, data: Uint8Array | ArrayBuffer): Promise<string>;
  get(key: string): Promise<Uint8Array | null>;
  delete(key: string): Promise<void>;
  listKeys(): Promise<string[]>;
}

function sanitizeAssetFilename(key: string): string {
  const safe = validateSafeIdentifier(key, "assetKey");
  if (!/^[A-Za-z0-9._-]+$/.test(safe)) {
    throw new Error("assetKey solo puede contener letras, números, punto, guion y guion bajo.");
  }
  return safe;
}

class MemoryFallbackStore implements BinaryAssetStore {
  readonly backend = "memory-fallback" as const;
  private readonly items = new Map<string, Uint8Array>();

  async put(key: string, data: Uint8Array | ArrayBuffer): Promise<string> {
    const safe = sanitizeAssetFilename(key);
    if (this.items.has(safe)) {
      throw new Error(`El activo inmutable '${safe}' ya existe y no se sobrescribirá.`);
    }
    const copy = data instanceof Uint8Array ? new Uint8Array(data) : new Uint8Array(data.slice(0));
    this.items.set(safe, copy);
    return safe;
  }

  async get(key: string): Promise<Uint8Array | null> {
    const safe = sanitizeAssetFilename(key);
    const existing = this.items.get(safe);
    return existing ? new Uint8Array(existing) : null;
  }

  async delete(key: string): Promise<void> {
    const safe = sanitizeAssetFilename(key);
    this.items.delete(safe);
  }

  async listKeys(): Promise<string[]> {
    return [...this.items.keys()].sort();
  }
}

class OpfsAssetStore implements BinaryAssetStore {
  readonly backend = "opfs" as const;

  private async getAssetDirectory(): Promise<FileSystemDirectoryHandle> {
    const root = await navigator.storage.getDirectory();
    return await root.getDirectoryHandle(ASSET_DIR, { create: true });
  }

  async put(key: string, data: Uint8Array | ArrayBuffer): Promise<string> {
    const safe = sanitizeAssetFilename(key);
    const dir = await this.getAssetDirectory();
    try {
      await dir.getFileHandle(safe, { create: false });
      throw new Error(`El activo inmutable '${safe}' ya existe en OPFS y no se sobrescribirá.`);
    } catch (error) {
      if (error instanceof Error && error.message.includes("no se sobrescribirá")) throw error;
    }
    const handle = await dir.getFileHandle(safe, { create: true });
    const writable = await handle.createWritable();
    try {
      const payload = data instanceof Uint8Array
        ? data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength)
        : data;
      await writable.write(payload as ArrayBuffer);
      await writable.close();
    } catch (error) {
      await writable.abort().catch(() => undefined);
      throw error;
    }
    return safe;
  }

  async get(key: string): Promise<Uint8Array | null> {
    const safe = sanitizeAssetFilename(key);
    const dir = await this.getAssetDirectory();
    try {
      const handle = await dir.getFileHandle(safe, { create: false });
      const file = await handle.getFile();
      return new Uint8Array(await file.arrayBuffer());
    } catch {
      return null;
    }
  }

  async delete(key: string): Promise<void> {
    const safe = sanitizeAssetFilename(key);
    const dir = await this.getAssetDirectory();
    try {
      await dir.removeEntry(safe);
    } catch {
      // Ignore missing asset on delete.
    }
  }

  async listKeys(): Promise<string[]> {
    const dir = await this.getAssetDirectory();
    const keys: string[] = [];
    const iterable = dir as FileSystemDirectoryHandle & {
      keys?: () => AsyncIterable<string>;
    };
    if (typeof iterable.keys === "function") {
      for await (const name of iterable.keys()) keys.push(name);
    }
    return keys.sort();
  }
}

export function createBinaryAssetStore(): BinaryAssetStore {
  if (typeof navigator !== "undefined" && typeof navigator.storage?.getDirectory === "function") {
    return new OpfsAssetStore();
  }
  return new MemoryFallbackStore();
}
