import { openLocalDatabase, PROJECT_STORE, transactionDone } from "./local-db";

export interface StoredProject {
  id: string;
  name: string;
  updatedAt: number;
  geojson: GeoJSON.FeatureCollection;
}

export async function saveProject(project: StoredProject): Promise<void> {
  const db = await openLocalDatabase();
  try {
    const transaction = db.transaction(PROJECT_STORE, "readwrite");
    transaction.objectStore(PROJECT_STORE).put(project);
    await transactionDone(transaction);
  } finally {
    db.close();
  }
}

export async function loadProject(id: string): Promise<StoredProject | undefined> {
  const db = await openLocalDatabase();
  try {
    const transaction = db.transaction(PROJECT_STORE, "readonly");
    return await new Promise<StoredProject | undefined>((resolve, reject) => {
      const request = transaction.objectStore(PROJECT_STORE).get(id);
      request.onsuccess = () => resolve(request.result as StoredProject | undefined);
      request.onerror = () => reject(request.error ?? new Error("Could not load project."));
    });
  } finally {
    db.close();
  }
}
