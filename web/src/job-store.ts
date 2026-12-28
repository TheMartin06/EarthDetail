import { recoverInterruptedJob, type ProcessingJob } from "./job-model";

const DB_NAME = "earthdetail-local";
const DB_VERSION = 2;
const JOB_STORE = "jobs";
const PROJECT_STORE = "projects";

function openDatabase(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(PROJECT_STORE)) db.createObjectStore(PROJECT_STORE, { keyPath: "id" });
      if (!db.objectStoreNames.contains(JOB_STORE)) db.createObjectStore(JOB_STORE, { keyPath: "id" });
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error ?? new Error("No se pudo abrir el almacenamiento de trabajos."));
    request.onblocked = () => reject(new Error("La actualización del almacenamiento está bloqueada por otra pestaña de EarthDetail."));
  });
}

function transactionDone(transaction: IDBTransaction): Promise<void> {
  return new Promise((resolve, reject) => {
    transaction.oncomplete = () => resolve();
    transaction.onerror = () => reject(transaction.error ?? new Error("Falló la transacción de trabajos."));
    transaction.onabort = () => reject(transaction.error ?? new Error("Se canceló la transacción de trabajos."));
  });
}

export async function saveJob<TInput, TResult>(job: ProcessingJob<TInput, TResult>): Promise<void> {
  const db = await openDatabase();
  try {
    const transaction = db.transaction(JOB_STORE, "readwrite");
    transaction.objectStore(JOB_STORE).put(job);
    await transactionDone(transaction);
  } finally {
    db.close();
  }
}

export async function loadJob<TInput = unknown, TResult = unknown>(id: string): Promise<ProcessingJob<TInput, TResult> | undefined> {
  const db = await openDatabase();
  try {
    const transaction = db.transaction(JOB_STORE, "readonly");
    const result = await new Promise<ProcessingJob<TInput, TResult> | undefined>((resolve, reject) => {
      const request = transaction.objectStore(JOB_STORE).get(id);
      request.onsuccess = () => resolve(request.result as ProcessingJob<TInput, TResult> | undefined);
      request.onerror = () => reject(request.error ?? new Error("No se pudo recuperar el trabajo."));
    });
    return result;
  } finally {
    db.close();
  }
}

export async function listJobs(): Promise<ProcessingJob[]> {
  const db = await openDatabase();
  try {
    const transaction = db.transaction(JOB_STORE, "readonly");
    return await new Promise<ProcessingJob[]>((resolve, reject) => {
      const request = transaction.objectStore(JOB_STORE).getAll();
      request.onsuccess = () => resolve(request.result as ProcessingJob[]);
      request.onerror = () => reject(request.error ?? new Error("No se pudieron listar los trabajos."));
    });
  } finally {
    db.close();
  }
}

export async function recoverInterruptedJobs(now = Date.now()): Promise<ProcessingJob[]> {
  const db = await openDatabase();
  try {
    const transaction = db.transaction(JOB_STORE, "readwrite");
    const store = transaction.objectStore(JOB_STORE);
    const jobs = await new Promise<ProcessingJob[]>((resolve, reject) => {
      const request = store.getAll();
      request.onsuccess = () => {
        const recovered = (request.result as ProcessingJob[]).map(job => recoverInterruptedJob(job, now));
        for (const job of recovered) {
          if (job.status === "queued" && (request.result as ProcessingJob[]).some(old => old.id === job.id && old.status === "running")) {
            store.put(job);
          }
        }
        resolve(recovered);
      };
      request.onerror = () => reject(request.error ?? new Error("No se pudieron recuperar los trabajos."));
    });
    await transactionDone(transaction);
    return jobs;
  } finally {
    db.close();
  }
}
