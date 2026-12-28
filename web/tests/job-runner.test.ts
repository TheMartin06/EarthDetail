import { describe, expect, it, vi } from "vitest";
import { LocalJobRunner } from "../src/job-runner";
import { createJob } from "../src/job-model";

describe("LocalJobRunner", () => {
  it("rejects duplicate execution of the same job", async () => {
    const runner = new LocalJobRunner(async () => undefined);
    const job = createJob("job-1", "test", {});
    let release!: () => void;
    let entered!: () => void;
    const started = new Promise<void>(resolve => { entered = resolve; });
    const pending = runner.run(job, async () => {
      entered();
      await new Promise<void>(resolve => { release = resolve; });
    });
    await started;
    await expect(runner.run(job, async () => undefined)).rejects.toThrow(/already running/);
    release();
    await pending;
  });

  it("reports cancellation when executor observes the abort signal", async () => {
    const runner = new LocalJobRunner(async () => undefined);
    const job = createJob("job-2", "test", {});
    let entered!: () => void;
    const started = new Promise<void>(resolve => { entered = resolve; });
    const pending = runner.run(job, async (_input, context) => {
      entered();
      await new Promise<void>(resolve => {
        context.signal.addEventListener("abort", () => resolve(), { once: true });
      });
      throw new DOMException("cancelled", "AbortError");
    });
    await started;
    expect(runner.cancel("job-2")).toBe(true);
    const result = await pending;
    expect(result.status).toBe("cancelled");
  });

  it("persists progress and terminal status", async () => {
    const persist = vi.fn(async () => undefined);
    const runner = new LocalJobRunner(persist);
    const result = await runner.run(createJob("job-3", "test", {}), async (_input, context) => {
      await context.reportProgress(50, "Halfway");
      return { ok: true };
    });
    expect(result.status).toBe("completed");
    expect(persist).toHaveBeenCalledTimes(3);
  });

  it("returns failed job cleanly even when persistence throws", async () => {
    const persist = vi.fn(async () => {
      throw new Error("QuotaExceededError");
    });
    const runner = new LocalJobRunner(persist);
    const result = await runner.run(createJob("job-4", "test", {}), async () => ({ ok: true }));
    expect(result.status).toBe("failed");
    expect(result.error).toContain("QuotaExceededError");
    expect(runner.isRunning("job-4")).toBe(false);
  });
});
