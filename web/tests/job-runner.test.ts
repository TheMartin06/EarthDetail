import { describe, expect, it } from "vitest";
import { LocalJobRunner } from "../src/job-runner";
import { createJob } from "../src/job-model";

describe("LocalJobRunner", () => {
  it("rejects duplicate execution of the same job", async () => {
    const runner = new LocalJobRunner();
    const job = createJob("job-1", "test", {});
    let release!: () => void;
    const pending = runner.run(job, () => new Promise<void>(resolve => { release = resolve; }));
    await Promise.resolve();
    await expect(runner.run(job, async () => undefined)).rejects.toThrow(/already running/);
    release();
    await pending;
  });

  it("reports cancellation when executor observes the abort signal", async () => {
    const runner = new LocalJobRunner();
    const job = createJob("job-2", "test", {});
    const pending = runner.run(job, async (_input, context) => {
      await new Promise<void>(resolve => {
        context.signal.addEventListener("abort", () => resolve(), { once: true });
      });
      throw new DOMException("cancelled", "AbortError");
    });
    await Promise.resolve();
    runner.cancel("job-2");
    const result = await pending;
    expect(result.status).toBe("cancelled");
  });
});
