export interface HardwareProfile {
  cpuThreads: number | null;
  recommendedConcurrency: number;
  deviceMemoryGb: number | null;
  webWorkers: boolean;
  sharedWorkers: boolean;
  webAssembly: boolean;
  webgl: boolean;
  webgpu: {
    apiPresent: boolean;
    adapterAvailable: boolean;
    maxBufferSize?: number;
  };
  indexedDB: boolean;
  opfs: boolean;
  webLocks: boolean;
  storageQuotaBytes: number | null;
  storageUsageBytes: number | null;
}

function detectWebGL(): boolean {
  if (typeof document === "undefined") return false;
  try {
    const canvas = document.createElement("canvas");
    return Boolean(canvas.getContext("webgl2") || canvas.getContext("webgl"));
  } catch {
    return false;
  }
}

export async function detectHardwareProfile(): Promise<HardwareProfile> {
  const nav = typeof navigator !== "undefined"
    ? navigator as Navigator & {
        deviceMemory?: number;
        gpu?: {
          requestAdapter?: () => Promise<{ limits?: { maxBufferSize?: number } } | null>;
        };
      }
    : undefined;

  const cpuThreads = typeof nav?.hardwareConcurrency === "number" && nav.hardwareConcurrency > 0
    ? nav.hardwareConcurrency
    : null;
  const recommendedConcurrency = Math.max(1, Math.min(4, (cpuThreads ?? 2) - 1));
  const deviceMemoryGb = typeof nav?.deviceMemory === "number" && nav.deviceMemory > 0
    ? nav.deviceMemory
    : null;

  const webWorkers = typeof Worker !== "undefined";
  const sharedWorkers = typeof SharedWorker !== "undefined";
  const webAssembly = typeof WebAssembly === "object";
  const webgl = detectWebGL();
  const hasIdb = typeof indexedDB !== "undefined";
  const opfs = typeof nav?.storage?.getDirectory === "function";
  const webLocks = typeof nav?.locks?.request === "function";

  let storageQuotaBytes: number | null = null;
  let storageUsageBytes: number | null = null;
  if (typeof nav?.storage?.estimate === "function") {
    try {
      const estimate = await nav.storage.estimate();
      if (typeof estimate.quota === "number") storageQuotaBytes = estimate.quota;
      if (typeof estimate.usage === "number") storageUsageBytes = estimate.usage;
    } catch {
      // Storage estimate may be unavailable in restricted contexts.
    }
  }

  const apiPresent = Boolean(nav?.gpu && typeof nav.gpu.requestAdapter === "function");
  let adapterAvailable = false;
  let maxBufferSize: number | undefined;
  if (apiPresent && nav?.gpu?.requestAdapter) {
    try {
      const adapter = await nav.gpu.requestAdapter();
      if (adapter) {
        adapterAvailable = true;
        if (typeof adapter.limits?.maxBufferSize === "number") {
          maxBufferSize = adapter.limits.maxBufferSize;
        }
      }
    } catch {
      adapterAvailable = false;
    }
  }

  return {
    cpuThreads,
    recommendedConcurrency,
    deviceMemoryGb,
    webWorkers,
    sharedWorkers,
    webAssembly,
    webgl,
    webgpu: { apiPresent, adapterAvailable, maxBufferSize },
    indexedDB: hasIdb,
    opfs,
    webLocks,
    storageQuotaBytes,
    storageUsageBytes
  };
}
