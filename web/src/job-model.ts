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

  // Re-queuing a failed/cancelled job resets progress and clears stale error/result.
  const base: ProcessingJob<TInput, TResult> = {
    id: job.id,
    kind: job.kind,
    status,
    progress: status === "completed" ? 100 : status === "queued" ? 0 : job.progress,
    stage: status === "completed"
      ? "Completado"
      : status === "failed"
        ? "Error"
        : status === "cancelled"
          ? "Cancelado"
          : status === "queued"
            ? "En cola"
            : "Procesando",
    input: job.input,
    createdAt: job.createdAt,
    updatedAt: now
  };

  if (status !== "queued") {
    const resolvedResult = result !== undefined ? result : job.result;
    if (resolvedResult !== undefined) base.result = resolvedResult;
    const resolvedError = error !== undefined ? error : job.error;
    if (resolvedError !== undefined) base.error = resolvedError;
  }

  return base;
}

/** Jobs interrupted by a closed tab are safely returned to the queue on next startup. */
export function recoverInterruptedJob<TInput, TResult>(job: ProcessingJob<TInput, TResult>, now = Date.now()): ProcessingJob<TInput, TResult> {
  if (job.status !== "running") return job;
  const recovered: ProcessingJob<TInput, TResult> = {
    id: job.id,
    kind: job.kind,
    status: "queued",
    progress: 0,
    stage: "Pendiente de reanudar",
    input: job.input,
    createdAt: job.createdAt,
    updatedAt: now
  };
  return recovered;
}
