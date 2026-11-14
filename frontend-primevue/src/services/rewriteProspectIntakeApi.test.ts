import { afterEach, expect, it, vi } from "vite-plus/test";
import {
  rewriteProspectIntakeApi,
  type RewriteProspectIntakePayload,
} from "./rewriteProspectIntakeApi";

const mocks = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));
vi.mock("@/services/api", () => ({ api: { get: mocks.get, post: mocks.post } }));
afterEach(() => vi.resetAllMocks());

it("loads prospect import agreements through rewrite options", async () => {
  const options = { agreements: [], lines_of_business: [] };
  mocks.get.mockResolvedValue({ data: { success: true, data: options } });
  expect(await rewriteProspectIntakeApi.getOptions("home", "2026-11-13", "123456")).toBe(options);
  expect(mocks.get).toHaveBeenCalledExactlyOnceWith("/policy-rewrite/prospects/quote-options", {
    params: { coverage_type: "home", start_date: "2026-11-13", existing_customer_code: "123456" },
  });
});

it("sends resolved people and contract data only to the rewrite intake endpoint", async () => {
  const payload: RewriteProspectIntakePayload = {
    coverage_type: "home",
    existing_customer_code: null,
    account_name: "Example",
    members: [{ key: "insured", first_name: "Example" }],
    named_insured_key: "insured",
    driver_member_keys: [],
    quote: {
      insurance_company_id: 1,
      line_of_business_id: 2,
      commission_agreement_id: 3,
      start_date: "2026-11-13",
      expiry_date: "2027-11-13",
      contract_data: { schema_version: 2, locations: [] },
    },
  };
  const result = { customer_code: "123456", quote: { id: 7 } };
  mocks.post.mockResolvedValue({ data: { success: true, data: result } });
  expect(await rewriteProspectIntakeApi.importQuote(payload)).toBe(result);
  expect(mocks.post).toHaveBeenCalledExactlyOnceWith(
    "/policy-rewrite/prospects/import-quote",
    payload,
  );
});
