import { describe, expect, it } from "vite-plus/test";
import { canRenewPolicy, canWritePolicy } from "./renewalEligibility";

describe("renewalEligibility", () => {
  it("allows issued, non-cancelled policies across all lines of business", () => {
    for (const status of ["issued", undefined] as const) {
      expect(
        canRenewPolicy({
          id: 1,
          status,
          recorded_status: "issued",
        }),
      ).toBe(true);
    }
  });

  it("blocks draft, withdrawn, cancelled, or already-renewed policies", () => {
    expect(canRenewPolicy(null)).toBe(false);
    expect(canRenewPolicy({ id: 1, status: "quote" })).toBe(false);
    expect(canRenewPolicy({ id: 1, status: "withdrawn" })).toBe(false);
    expect(canRenewPolicy({ id: 1, status: "issued", is_historical_stub: true })).toBe(false);
    expect(canRenewPolicy({ id: 1, status: "issued", recorded_status: "cancelled" })).toBe(false);
    expect(canRenewPolicy({ id: 1, status: "issued" }, { cancelled: true })).toBe(false);
    expect(canRenewPolicy({ id: 1, status: "issued" }, { hasIssuedRenewal: true })).toBe(false);
    expect(
      canRenewPolicy(
        { id: 1, status: "issued" },
        { policies: [{ renewal_of_id: 1, status: "issued" }] },
      ),
    ).toBe(false);
  });

  it("still allows renewal when only a draft or withdrawn renewal exists", () => {
    expect(
      canRenewPolicy(
        { id: 1, status: "issued" },
        {
          policies: [
            { renewal_of_id: 1, status: "quote" },
            { renewal_of_id: 1, status: "withdrawn" },
          ],
        },
      ),
    ).toBe(true);
  });

  it("enforces strict policies.write permission without owner bypass", () => {
    expect(
      canWritePolicy(
        {
          user: { id: 5 },
          canManageOwned: () => true,
          hasPermission: () => false,
        },
        5,
        5,
      ),
    ).toBe(false);
    expect(
      canWritePolicy(
        {
          user: { id: 5 },
          hasPermission: (key) => key === "policies.write",
        },
        9,
      ),
    ).toBe(true);
    expect(canWritePolicy({ hasPermission: (key) => key === "policies.write" })).toBe(true);
    expect(canWritePolicy({ hasPermission: () => false })).toBe(false);
  });
});
