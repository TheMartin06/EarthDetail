export type JobStatus = "queued" | "running" | "completed" | "failed" | "cancelled";

export interface ProcessingJob<TInput = unknown, TResult = unknown> {
  id: string;
  kind: string;
  status: JobStatus;
  progress: number;
  stage: string;
  input: TInput;
  result?: TResult;
  error?: string;
  createdAt: number;
  updatedAt: number;
}

export function createJob<TInput, TResult = unknown>(id: string, kind: string, input: TInput, now = Date.now()): ProcessingJob<TInput, TResult> {
  if (!id.trim() || !kind.trim()) throw new Error("Job id and kind are required.");
  return { id, kind, status: "queued", progress: 0, stage: "En cola", input, createdAt: now, updatedAt: now };
}

export function updateJobProgress<TInput, TResult>(
  job: ProcessingJob<TInput, TResult>,
  progress: number,
  stage: string,
  now = Date.now()
): ProcessingJob<TInput, TResult> {
  if (job.status !== "running") throw new Error("Only running jobs can report progress.");
  if (!Number.isFinite(progress) || progress < job.progress || progress < 0 || progress > 100) {
    throw new Error("Job progress must be finite, monotonic and between 0 and 100.");
  }
  return { ...job, progress, stage, updatedAt: now };
}

export function transitionJob<TInput, TResult>(
  job: ProcessingJob<TInput, TResult>,
  status: JobStatus,
  now = Date.now(),
  result?: TResult,
  error?: string
): ProcessingJob<TInput, TResult> {
  const allowed: Record<JobStatus, JobStatus[]> = {
    queued: ["running", "cancelled"],
    running: ["completed", "failed", "cancelled"],
    completed: [],
    failed: ["queued"],
    cancelled: ["queued"]
  };
  if (!allowed[job.status].includes(status)) {
    throw new Error(`Invalid job transition: ${job.status} -> ${status}.`);
  }
  return {
    ...job,
    status,
    progress: status === "completed" ? 100 : job.progress,
    stage: status === "completed" ? "Completado" : status === "failed" ? "Error" : status === "cancelled" ? "Cancelado" : status === "queued" ? "En cola" : "Procesando",
    ...(result === undefined ? {} : { result }),
    ...(error === undefined ? {} : { error }),
    updatedAt: now
  };
}

/** Jobs interrupted by a closed tab are safely returned to the queue on next startup. */
export function recoverInterruptedJob<TInput, TResult>(job: ProcessingJob<TInput, TResult>, now = Date.now()): ProcessingJob<TInput, TResult> {
  if (job.status !== "running") return job;
  return { ...job, status: "queued", stage: "Pendiente de reanudar", updatedAt: now };
}
