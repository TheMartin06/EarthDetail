import { recoverInterruptedJob, type ProcessingJob } from "./job-model";
import { JOB_STORE, openLocalDatabase, transactionDone } from "./local-db";

export async function saveJob<TInput, TResult>(job: ProcessingJob<TInput, TResult>): Promise<void> {
  const db = await openLocalDatabase();
  try {
    const transaction = db.transaction(JOB_STORE, "readwrite");
    transaction.objectStore(JOB_STORE).put(job);
    await transactionDone(transaction);
  } finally {
    db.close();
  }
}

export async function loadJob<TInput = unknown, TResult = unknown>(id: string): Promise<ProcessingJob<TInput, TResult> | undefined> {
  const db = await openLocalDatabase();
  try {
    const transaction = db.transaction(JOB_STORE, "readonly");
    return await new Promise<ProcessingJob<TInput, TResult> | undefined>((resolve, reject) => {
      const request = transaction.objectStore(JOB_STORE).get(id);
      request.onsuccess = () => resolve(request.result as ProcessingJob<TInput, TResult> | undefined);
      request.onerror = () => reject(request.error ?? new Error("No se pudo recuperar el trabajo."));
    });
  } finally {
    db.close();
  }
}

export async function listJobs(): Promise<ProcessingJob[]> {
  const db = await openLocalDatabase();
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
  const db = await openLocalDatabase();
  try {
    const transaction = db.transaction(JOB_STORE, "readwrite");
    const store = transaction.objectStore(JOB_STORE);
    const jobs = await new Promise<ProcessingJob[]>((resolve, reject) => {
      const request = store.getAll();
      request.onsuccess = () => {
        const existing = request.result as ProcessingJob[];
        const recovered = existing.map(job => {
          if (job.status !== "running") return job;
          const next = recoverInterruptedJob(job, now);
          store.put(next);
          return next;
        });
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
