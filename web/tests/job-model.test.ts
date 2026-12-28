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

  it("recovers interrupted jobs to the queue", () => {
    const running = transitionJob(createJob("job-1", "photogrammetry", {}), "running");
    expect(recoverInterruptedJob(running)).toMatchObject({ status: "queued", stage: "Pendiente de reanudar" });
  });

  it("does not alter completed jobs during recovery", () => {
    const completed = transitionJob(transitionJob(createJob("job-1", "analysis", {}), "running"), "completed");
    expect(recoverInterruptedJob(completed)).toBe(completed);
  });
});
