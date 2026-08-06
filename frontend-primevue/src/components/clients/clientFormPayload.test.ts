import { describe, expect, it } from "vite-plus/test";
import { buildCommercialMemberPayload } from "./clientFormPayload";

describe("buildCommercialMemberPayload", () => {
  it("includes entered address, phone, and email data for commercial accounts", () => {
    const payload = buildCommercialMemberPayload({
      companyName: "Acme Corp",
      phones: [{ type: "mobile", number: "555-0000" }],
      emails: [{ type: "work", email: "ops@acme.com" }],
      address1: "123 Main St",
      address2: "Suite 100",
      city: "Toronto",
      province: "ON",
      postal_code: "M5V 2T6",
      isPrimary: true,
      notes: "Commercial account",
    });

    expect(payload.company_name).toBe("Acme Corp");
    expect(payload.phones).toEqual([{ type: "mobile", number: "555-0000" }]);
    expect(payload.emails).toEqual([{ type: "work", email: "ops@acme.com" }]);
    expect(payload.addresses).toEqual([
      {
        type: "mailing",
        is_primary: true,
        address1: "123 Main St",
        address2: "Suite 100",
        city: "Toronto",
        province: "ON",
        postal_code: "M5V 2T6",
      },
    ]);
  });
});
