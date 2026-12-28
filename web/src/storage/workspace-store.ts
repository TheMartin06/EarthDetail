import {
  LAYER_STORE,
  openLocalDatabase,
  PHOTO_STORE,
  REVIEW_STORE,
  transactionDone,
  withMultiTabLock,
  WORKSPACE_PROJECT_STORE
} from "../local-db";
import type {
  PhotoAssetRecord,
  ReviewCandidate,
  WorkspaceLayer,
  WorkspaceProject
} from "../core/types";

function requestToPromise<T>(request: IDBRequest<T>, fallbackMessage: string): Promise<T> {
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error ?? new Error(fallbackMessage));
  });
}

export async function listWorkspaceProjects(): Promise<WorkspaceProject[]> {
  const db = await openLocalDatabase();
  try {
    const tx = db.transaction(WORKSPACE_PROJECT_STORE, "readonly");
    const items = await requestToPromise<WorkspaceProject[]>(
      tx.objectStore(WORKSPACE_PROJECT_STORE).getAll(),
      "No se pudieron listar los proyectos."
    );
    return items.sort((a, b) => b.updatedAt - a.updatedAt);
  } finally {
    db.close();
  }
}

export async function saveWorkspaceProject(project: WorkspaceProject): Promise<void> {
  await withMultiTabLock(`project:${project.id}`, async () => {
    const db = await openLocalDatabase();
    try {
      const tx = db.transaction(WORKSPACE_PROJECT_STORE, "readwrite");
      tx.objectStore(WORKSPACE_PROJECT_STORE).put(project);
      await transactionDone(tx);
    } finally {
      db.close();
    }
  });
}

export async function listProjectLayers(projectId: string): Promise<WorkspaceLayer[]> {
  const db = await openLocalDatabase();
  try {
    const tx = db.transaction(LAYER_STORE, "readonly");
    const index = tx.objectStore(LAYER_STORE).index("by_project");
    const items = await requestToPromise<WorkspaceLayer[]>(
      index.getAll(projectId),
      "No se pudieron cargar las capas del proyecto."
    );
    return items.sort((a, b) => a.order - b.order || a.createdAt - b.createdAt);
  } finally {
    db.close();
  }
}

export async function saveWorkspaceLayer(layer: WorkspaceLayer): Promise<void> {
  await withMultiTabLock(`layer:${layer.id}`, async () => {
    const db = await openLocalDatabase();
    try {
      const tx = db.transaction(LAYER_STORE, "readwrite");
      tx.objectStore(LAYER_STORE).put(layer);
      await transactionDone(tx);
    } finally {
      db.close();
    }
  });
}

export async function deleteWorkspaceLayer(layerId: string): Promise<void> {
  await withMultiTabLock(`layer:${layerId}`, async () => {
    const db = await openLocalDatabase();
    try {
      const tx = db.transaction(LAYER_STORE, "readwrite");
      tx.objectStore(LAYER_STORE).delete(layerId);
      await transactionDone(tx);
    } finally {
      db.close();
    }
  });
}

export async function listReviewCandidates(projectId: string): Promise<ReviewCandidate[]> {
  const db = await openLocalDatabase();
  try {
    const tx = db.transaction(REVIEW_STORE, "readonly");
    const index = tx.objectStore(REVIEW_STORE).index("by_project");
    const items = await requestToPromise<ReviewCandidate[]>(
      index.getAll(projectId),
      "No se pudo cargar la cola de revisión."
    );
    return items.sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
  } finally {
    db.close();
  }
}

export async function saveReviewCandidate(candidate: ReviewCandidate): Promise<void> {
  await withMultiTabLock(`review:${candidate.candidateId}`, async () => {
    const db = await openLocalDatabase();
    try {
      const tx = db.transaction(REVIEW_STORE, "readwrite");
      tx.objectStore(REVIEW_STORE).put(candidate);
      await transactionDone(tx);
    } finally {
      db.close();
    }
  });
}

export async function listProjectPhotos(projectId: string): Promise<PhotoAssetRecord[]> {
  const db = await openLocalDatabase();
  try {
    const tx = db.transaction(PHOTO_STORE, "readonly");
    const index = tx.objectStore(PHOTO_STORE).index("by_project");
    const items = await requestToPromise<PhotoAssetRecord[]>(
      index.getAll(projectId),
      "No se pudieron cargar las fotografías del proyecto."
    );
    return items.sort((a, b) => a.filename.localeCompare(b.filename));
  } finally {
    db.close();
  }
}

export async function savePhotoAsset(photo: PhotoAssetRecord): Promise<void> {
  await withMultiTabLock(`photo:${photo.id}`, async () => {
    const db = await openLocalDatabase();
    try {
      const tx = db.transaction(PHOTO_STORE, "readwrite");
      tx.objectStore(PHOTO_STORE).put(photo);
      await transactionDone(tx);
    } finally {
      db.close();
    }
  });
}

export interface PortableProjectBundle {
  schemaVersion: 1;
  exportedAt: string;
  project: WorkspaceProject;
  layers: WorkspaceLayer[];
  reviewCandidates: ReviewCandidate[];
  photos: PhotoAssetRecord[];
}

export function buildPortableProjectBundle(
  project: WorkspaceProject,
  layers: WorkspaceLayer[],
  reviewCandidates: ReviewCandidate[],
  photos: PhotoAssetRecord[]
): PortableProjectBundle {
  return {
    schemaVersion: 1,
    exportedAt: new Date().toISOString(),
    project: structuredClone(project),
    layers: structuredClone(layers),
    reviewCandidates: structuredClone(reviewCandidates),
    photos: structuredClone(photos)
  };
}
