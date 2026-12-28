import { describe, expect, it } from "vitest";
import { createJob, recoverInterruptedJob, transitionJob, updateJobProgress } from "../src/job-model";

describe("local processing job model", () => {
  it("creates a queued job", () => {
    expect(createJob("job-1", "geojson-import", { file: "azabal.geojson" }, 10)).toMatchObject({
      id: "job-1", status: "queued", progress: 0, createdAt: 10
    });
  });

  it("requires monotonic progress while running", () => {
    const running = transitionJob(createJob("job-1", "analysis", {}), "running");
    expect(updateJobProgress(running, 25, "Validando").progress).toBe(25);
    expect(() => updateJobProgress(running, 101, "Inválido")).toThrow(/progress/);
    const progressed = updateJobProgress(running, 25, "Validando");
    expect(() => updateJobProgress(progressed, 20, "Retroceso")).toThrow(/progress/);
  });

  it("rejects invalid state transitions", () => {
    const queued = createJob("job-1", "analysis", {});
    expect(() => transitionJob(queued, "completed")).toThrow(/Invalid job transition/);
  });

  it("can complete a running job", () => {
    const running = transitionJob(createJob("job-1", "analysis", {}), "running");
    expect(transitionJob(running, "completed", Date.now(), { count: 4 })).toMatchObject({
      status: "completed", progress: 100, result: { count: 4 }
    });
  });

  it("resets progress and clears stale error when re-queuing a failed job", () => {
    const running = updateJobProgress(transitionJob(createJob("job-1", "analysis", {}), "running"), 70, "Mitad");
    const failed = transitionJob(running, "failed", Date.now(), undefined, "Error temporal");
    const requeued = transitionJob(failed, "queued");
    expect(requeued.progress).toBe(0);
    expect(requeued.error).toBeUndefined();
    const restarted = transitionJob(requeued, "running");
    expect(updateJobProgress(restarted, 10, "Reintento").progress).toBe(10);
  });

  it("recovers interrupted jobs to the queue with progress reset for safe resume", () => {
    const running = updateJobProgress(transitionJob(createJob("job-1", "photogrammetry", {}), "running"), 55, "Extrayendo");
    const recovered = recoverInterruptedJob(running);
    expect(recovered).toMatchObject({ status: "queued", progress: 0, stage: "Pendiente de reanudar" });
    const resumed = transitionJob(recovered, "running");
    expect(updateJobProgress(resumed, 10, "Reanudado").progress).toBe(10);
  });

  it("does not alter completed jobs during recovery", () => {
    const completed = transitionJob(transitionJob(createJob("job-1", "analysis", {}), "running"), "completed");
    expect(recoverInterruptedJob(completed)).toBe(completed);
  });
});
