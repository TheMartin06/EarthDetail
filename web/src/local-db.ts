export const DB_NAME = "earthdetail-local";
export const DB_VERSION = 3;
export const PROJECT_STORE = "projects";
export const JOB_STORE = "jobs";
export const WORKSPACE_PROJECT_STORE = "workspace_projects";
export const LAYER_STORE = "layers";
export const REVIEW_STORE = "review_candidates";
export const PHOTO_STORE = "photos";

export function openLocalDatabase(): Promise<IDBDatabase> {
  if (typeof indexedDB === "undefined") {
    return Promise.reject(new Error("IndexedDB no está disponible en este navegador."));
  }
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(PROJECT_STORE)) {
        db.createObjectStore(PROJECT_STORE, { keyPath: "id" });
      }
      if (!db.objectStoreNames.contains(JOB_STORE)) {
        db.createObjectStore(JOB_STORE, { keyPath: "id" });
      }
      if (!db.objectStoreNames.contains(WORKSPACE_PROJECT_STORE)) {
        db.createObjectStore(WORKSPACE_PROJECT_STORE, { keyPath: "id" });
      }
      if (!db.objectStoreNames.contains(LAYER_STORE)) {
        const layers = db.createObjectStore(LAYER_STORE, { keyPath: "id" });
        layers.createIndex("by_project", "projectId", { unique: false });
      }
      if (!db.objectStoreNames.contains(REVIEW_STORE)) {
        const reviews = db.createObjectStore(REVIEW_STORE, { keyPath: "candidateId" });
        reviews.createIndex("by_project", "projectId", { unique: false });
      }
      if (!db.objectStoreNames.contains(PHOTO_STORE)) {
        const photos = db.createObjectStore(PHOTO_STORE, { keyPath: "id" });
        photos.createIndex("by_project", "projectId", { unique: false });
      }
    };
    request.onsuccess = () => {
      const db = request.result;
      db.onversionchange = () => db.close();
      resolve(db);
    };
    request.onerror = () => reject(request.error ?? new Error("No se pudo abrir el almacenamiento local."));
    request.onblocked = () => reject(new Error("La actualización del almacenamiento está bloqueada por otra pestaña de EarthDetail."));
  });
}

export function transactionDone(transaction: IDBTransaction): Promise<void> {
  return new Promise((resolve, reject) => {
    transaction.oncomplete = () => resolve();
    transaction.onerror = () => reject(transaction.error ?? new Error("Falló la transacción de almacenamiento local."));
    transaction.onabort = () => reject(transaction.error ?? new Error("Se canceló la transacción de almacenamiento local."));
  });
}

export async function withMultiTabLock<T>(lockName: string, action: () => Promise<T>): Promise<T> {
  const locks = typeof navigator !== "undefined" ? navigator.locks : undefined;
  if (locks && typeof locks.request === "function") {
    return await locks.request(`earthdetail:${lockName}`, action);
  }
  return await action();
}
