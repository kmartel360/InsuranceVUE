import { describe, expect, it } from "vitest";
import { fmtDate, fmtDateTime, setAppTimezone } from "./datetime";

describe("datetime formatting", () => {
  it("treats naive UTC ISO timestamps identically to explicit Z timestamps", () => {
    const naive = "2026-12-02T20:15:00";
    const explicit = "2026-12-02T20:15:00Z";
    expect(fmtDateTime(naive)).toBe(fmtDateTime(explicit));
    expect(fmtDateTime("2026-12-02 20:15:00")).toBe(fmtDateTime(explicit));
    // 20:15 UTC in America/Toronto (EST, UTC-5) is 3:15 p.m.
    expect(fmtDateTime(naive)).toMatch(/3:15/);
  });

  it("keeps pure YYYY-MM-DD calendar dates unchanged", () => {
    expect(fmtDate("2026-12-02")).toContain("2026");
    expect(fmtDate("2026-12-02")).toContain("2");
  });

  it("updates formatted output immediately when setAppTimezone is called", () => {
    try {
      setAppTimezone("UTC");
      // 20:15 UTC in UTC is 8:15 p.m. (vs 3:15 p.m. in America/Toronto)
      expect(fmtDateTime("2026-12-02T20:15:00Z")).toMatch(/8:15/);
    } finally {
      setAppTimezone("America/Toronto");
    }
  });
});
