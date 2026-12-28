import { transitionJob, updateJobProgress, type ProcessingJob } from "./job-model";
import { saveJob } from "./job-store";

export type JobExecutor<TInput, TResult> = (
  input: TInput,
  context: { signal: AbortSignal; reportProgress: (progress: number, stage: string) => Promise<void> }
) => Promise<TResult>;

export class LocalJobRunner {
  private active = new Map<string, AbortController>();

  constructor(private readonly persist: (job: ProcessingJob) => Promise<void> = saveJob) {}

  isRunning(jobId: string): boolean {
    return this.active.has(jobId);
  }

  async run<TInput, TResult>(
    queuedJob: ProcessingJob<TInput, TResult>,
    executor: JobExecutor<TInput, TResult>
  ): Promise<ProcessingJob<TInput, TResult>> {
    if (this.active.has(queuedJob.id)) throw new Error(`Job ${queuedJob.id} is already running.`);
    if (queuedJob.status !== "queued") throw new Error("Only queued jobs can be started.");

    const controller = new AbortController();
    this.active.set(queuedJob.id, controller);
    let current = transitionJob(queuedJob, "running");
    try {
      await this.persist(current);
      if (controller.signal.aborted) throw new DOMException("Job cancelled.", "AbortError");
      const result = await executor(current.input, {
        signal: controller.signal,
        reportProgress: async (progress, stage) => {
          if (controller.signal.aborted) throw new DOMException("Job cancelled.", "AbortError");
          current = updateJobProgress(current, progress, stage);
          await this.persist(current);
        }
      });
      if (controller.signal.aborted) throw new DOMException("Job cancelled.", "AbortError");
      current = transitionJob(current, "completed", Date.now(), result);
      await this.persist(current);
      return current;
    } catch (error) {
      if (controller.signal.aborted || (error instanceof DOMException && error.name === "AbortError")) {
        current = transitionJob(current, "cancelled");
      } else {
        current = transitionJob(current, "failed", Date.now(), undefined,
          error instanceof Error ? error.message : "Unknown processing error.");
      }
      try {
        await this.persist(current);
      } catch {
        // Keep terminal failure/cancellation observable even if local storage is full or unavailable.
      }
      return current;
    } finally {
      this.active.delete(queuedJob.id);
    }
  }

  cancel(jobId: string): boolean {
    const controller = this.active.get(jobId);
    if (!controller) return false;
    controller.abort();
    return true;
  }
}
