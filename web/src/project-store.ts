export interface StoredProject {
  id: string;
  name: string;
  updatedAt: number;
  geojson: GeoJSON.FeatureCollection;
}

const DB_NAME = "earthdetail-local";
const STORE_NAME = "projects";
const DB_VERSION = 2;

function openDatabase(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) db.createObjectStore(STORE_NAME, { keyPath: "id" });
      if (!db.objectStoreNames.contains("jobs")) db.createObjectStore("jobs", { keyPath: "id" });
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error ?? new Error("Could not open local project storage."));
  });
}

export async function saveProject(project: StoredProject): Promise<void> {
  const db = await openDatabase();
  await new Promise<void>((resolve, reject) => {
    const transaction = db.transaction(STORE_NAME, "readwrite");
    transaction.objectStore(STORE_NAME).put(project);
    transaction.oncomplete = () => resolve();
    transaction.onerror = () => reject(transaction.error ?? new Error("Could not save project."));
    transaction.onabort = () => reject(transaction.error ?? new Error("Project save was aborted."));
  });
  db.close();
}

export async function loadProject(id: string): Promise<StoredProject | undefined> {
  const db = await openDatabase();
  const result = await new Promise<StoredProject | undefined>((resolve, reject) => {
    const request = db.transaction(STORE_NAME, "readonly").objectStore(STORE_NAME).get(id);
    request.onsuccess = () => resolve(request.result as StoredProject | undefined);
    request.onerror = () => reject(request.error ?? new Error("Could not load project."));
  });
  db.close();
  return result;
}
