import { describe, it, expect } from "vite-plus/test";

// Smoke test — verifies the test runner is wired up correctly
describe("Vitest setup", () => {
  it("works", () => {
    expect(1 + 1).toBe(2);
  });
});
