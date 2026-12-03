import { afterEach, expect, it, vi } from "vite-plus/test";
import {
  mapRewriteAutoPdf,
  policyRewriteApi,
  rewriteCoveragesForEditor,
  rewriteCoveragesFromEditor,
  type RewriteAutoCoverage,
} from "./policyRewriteApi";
import { COVERAGE_META } from "@/modules/policy-rewrite/services/autoEditor";

const mocks = vi.hoisted(() => ({ post: vi.fn(), get: vi.fn(), put: vi.fn() }));
vi.mock("@/services/api", () => ({ api: { post: mocks.post, get: mocks.get, put: mocks.put } }));
afterEach(() => vi.resetAllMocks());

it("lists Auto records through the generic endpoint with an explicit line filter and encodes customerCode", async () => {
  const quotes = [{ id: 9, contract_data: { vehicles: [], drivers: [] } }];
  mocks.get.mockResolvedValue({ data: { success: true, data: quotes } });
  expect(await policyRewriteApi.listQuotes("AB/123", "auto")).toEqual(quotes);
  expect(mocks.get).toHaveBeenCalledExactlyOnceWith(
    "/accounts/AB%2F123/policy-rewrite/quotes",
    { params: { coverage_type: "auto" } },
  );
});

it("lists generic rewrite quotes with an optional line filter", async () => {
  const quotes = [{ id: 10, coverage_type: "home", contract_data: { policy_type: "homeowner" } }];
  mocks.get.mockResolvedValue({ data: { success: true, data: quotes } });

  expect(await policyRewriteApi.listQuotes("123456")).toEqual(quotes);
  expect(mocks.get).toHaveBeenLastCalledWith("/accounts/123456/policy-rewrite/quotes");

  expect(await policyRewriteApi.listQuotes("123456", "home")).toEqual(quotes);
  expect(mocks.get).toHaveBeenLastCalledWith("/accounts/123456/policy-rewrite/quotes", {
    params: { coverage_type: "home" },
  });

  expect(await policyRewriteApi.listQuotes("123456", "form")).toEqual(quotes);
  expect(mocks.get).toHaveBeenLastCalledWith("/accounts/123456/policy-rewrite/quotes", {
    params: { coverage_type: "form" },
  });
});

it.each(["home", "form", "commercial"] as const)("loads quote options for %s lines", async (coverageType) => {
  const options = { start_date: "2026-12-01", agreements: [], lines_of_business: [] };
  mocks.get.mockResolvedValue({ data: { success: true, data: options } });

  expect(await policyRewriteApi.quoteOptions("123456", "2026-12-01", coverageType)).toEqual(options);
  expect(mocks.get).toHaveBeenCalledExactlyOnceWith(
    "/accounts/123456/policy-rewrite/quote-options",
    { params: { start_date: "2026-12-01", coverage_type: coverageType } },
  );
});

it("creates and updates through the canonical endpoint without translating contract_data", async () => {
  const quote = { id: 9, contract_data: { vehicles: [], drivers: [] } };
  const payload = {
    insurance_company_id: 2,
    line_of_business_id: 3,
    commission_agreement_id: 4,
    start_date: "2026-12-01",
    expiry_date: "2027-12-01",
    named_insured_ids: [5],
    contract_data: quote.contract_data,
  };
  mocks.post.mockResolvedValue({ data: { success: true, data: quote } });
  mocks.put.mockResolvedValue({ data: { success: true, data: quote } });
  expect(await policyRewriteApi.createAutoQuote("123456", payload)).toEqual(quote);
  expect(mocks.post).toHaveBeenCalledExactlyOnceWith(
    "/accounts/123456/policy-rewrite/quotes", payload,
  );
  const update = { ...payload, version: 6 };
  expect(await policyRewriteApi.updateAutoQuote("123456", 9, update)).toEqual(quote);
  expect(mocks.put).toHaveBeenCalledExactlyOnceWith(
    "/accounts/123456/policy-rewrite/quotes/9", update,
  );
});

it.each([false, true])(
  "previews and commits only the scoped cancellation route (renewal=%s)",
  async (renewal) => {
    mocks.post.mockResolvedValue({ data: { success: true, data: { version: 5 } } });
    const payload = { version: 4, affected_change_ids: [7, 5], financials: null };
    const path = `/accounts/123456/policy-rewrite/quotes/9/${renewal ? "renewal-cancellation" : "cancellations"}`;
    await policyRewriteApi.previewAutoCancellation("123456", 9, { version: 4 }, renewal);
    expect(mocks.post).toHaveBeenLastCalledWith(path + "/preview", { version: 4 });
    await policyRewriteApi.cancelAutoPolicy("123456", 9, payload, renewal);
    expect(mocks.post).toHaveBeenLastCalledWith(path, payload);
  },
);
it("prepares renewal with actual insurer issuance and withdraws only the selected cancellation", async () => {
  mocks.post.mockResolvedValue({ data: { success: true, data: {} } });
  const renewal = {
    version: 4,
    insurer_issued_at: "2026-12-12T12:00",
    commission_agreement_id: 2,
    expiry_date: "2028-01-01",
    premium: 0,
  };
  await policyRewriteApi.createRenewal("123456", 9, renewal);
  expect(mocks.post).toHaveBeenLastCalledWith(
    "/accounts/123456/policy-rewrite/quotes/9/renewals",
    renewal,
  );
  const withdrawal = { version: 5, action: "rescind" as const, financials: null };
  await policyRewriteApi.restoreAutoCancellation("123456", 9, 6, withdrawal);
  expect(mocks.post).toHaveBeenLastCalledWith(
    "/accounts/123456/policy-rewrite/quotes/9/cancellations/6/restore",
    withdrawal,
  );
});
it("separates change and lifecycle transaction IDs on finalization", async () => {
  mocks.post.mockResolvedValue({ data: { success: true, data: {} } });
  const payload = { version: 4, premium: -123.45, statement_month: "2026-12" };
  await policyRewriteApi.finalizeAutoChangeTransaction("123456", 9, 1, payload);
  expect(mocks.post).toHaveBeenLastCalledWith(
    "/accounts/123456/policy-rewrite/quotes/9/changes/transactions/1/finalize",
    payload,
  );
  await policyRewriteApi.finalizeAutoLifecycleTransaction("123456", 9, 1, payload);
  expect(mocks.post).toHaveBeenLastCalledWith(
    "/accounts/123456/policy-rewrite/quotes/9/cancellations/transactions/1/finalize",
    payload,
  );
});
it.each([null, { statement_month: "2026-11" }])(
  "issues atomically with the explicit financial choice %j",
  async (financials) => {
    const result = { id: 9, status: "issued" };
    mocks.post.mockResolvedValue({ data: { success: true, data: result } });
    expect(await policyRewriteApi.issueQuote("123456", 9, 4, financials)).toEqual(result);
    expect(mocks.post).toHaveBeenCalledExactlyOnceWith(
      "/accounts/123456/policy-rewrite/quotes/9/issue",
      { version: 4, financials },
    );
    expect(mocks.get).not.toHaveBeenCalled();
  },
);
it("preserves version-only issue callers without implicitly choosing pending", async () => {
  mocks.post.mockResolvedValue({ data: { success: true, data: {} } });
  await policyRewriteApi.issueQuote("123456", 9, 4);
  expect(mocks.post).toHaveBeenCalledWith("/accounts/123456/policy-rewrite/quotes/9/issue", {
    version: 4,
  });
});

it("finalizes only the account-scoped rewrite transaction with month and loaded version", async () => {
  const result = { quote_id: 9, version: 6, transaction: { status: "confirmed" } };
  mocks.post.mockResolvedValue({ data: { success: true, data: result } });
  const payload = { version: 5, statement_month: "2026-11" };
  expect(await policyRewriteApi.finalizeAutoFinancials("123456", 9, payload)).toEqual(result);
  expect(mocks.post).toHaveBeenCalledWith(
    "/accounts/123456/policy-rewrite/quotes/9/finalize-financials",
    payload,
  );
  expect(mocks.get).not.toHaveBeenCalled();
});

it("reads stored revisions from the account-scoped rewrite endpoint", async () => {
  const detail = { quote_id: 9, status: "issued", revisions: [] };
  mocks.get.mockResolvedValue({ data: { success: true, data: detail } });
  expect(await policyRewriteApi.getAutoRevisions("123456", 9)).toEqual(detail);
  expect(mocks.get).toHaveBeenCalledWith("/accounts/123456/policy-rewrite/quotes/9/revisions");
  expect(mocks.post).not.toHaveBeenCalled();
});
it("uses rewrite-owned PDF extraction without creating any policy records", async () => {
  const parsed = {
    insured_name: "Jane Doe",
    vehicles: [],
    drivers: [],
    carrier: null,
    effective_date: null,
  };
  mocks.post.mockResolvedValue({ data: { success: true, data: parsed } });
  const file = new File(["PDF"], "quote.pdf", { type: "application/pdf" });
  expect(await policyRewriteApi.parseAutoQuotePdf(file)).toEqual(parsed);
  expect(mocks.post).toHaveBeenCalledTimes(1);
  const [path, form, options] = mocks.post.mock.calls[0];
  expect(path).toBe("/policy-rewrite/auto/parse-quote");
  expect(form).toBeInstanceOf(FormData);
  expect(form.get("file")).toBe(file);
  expect(options.headers["Content-Type"]).toBe("multipart/form-data");
});

it("roundtrips every production coverage including custom amounts, zeros and metadata", () => {
  const rows: RewriteAutoCoverage[] = COVERAGE_META.map((meta) => ({
    coverage_code: meta.code,
    state: "included",
    limit_amount: "3000123.45",
    deductible: "0",
    quoted_premium: meta.code === "tpl" ? "268.00" : null,
    quoted_premium_breakdown:
      meta.code === "tpl" ? { bodily_injury: "268.00", property_damage: "0.00" } : null,
    endorsements: [{ code: "CUSTOM", label: "Keep me", extra: "Preserved" }],
    notes: meta.code === "accident_benefits" ? '{"income_replacement":"800"}' : "Custom note",
  }));
  const output = rewriteCoveragesFromEditor(rewriteCoveragesForEditor(rows, "owned"));
  expect(output).toHaveLength(COVERAGE_META.length);
  for (const row of output) {
    expect(row).toMatchObject({
      limit_amount: 3000123.45,
      deductible: 0,
      state: "included",
      endorsements: [{ code: "CUSTOM", label: "Keep me", extra: "Preserved" }],
    });
    expect(row).not.toHaveProperty("is_waived");
  }
  expect(output.find((row) => row.coverage_code === "tpl")).toMatchObject({
    quoted_premium: 268,
    quoted_premium_breakdown: { bodily_injury: 268, property_damage: 0 },
  });
  expect(
    JSON.parse(output.find((row) => row.coverage_code === "accident_benefits")!.notes!),
  ).toMatchObject({ income_replacement: "800", funeral: "6000" });
});

it("moves older liability endorsements to production standalone rows without losing metadata", () => {
  const output = rewriteCoveragesFromEditor(
    rewriteCoveragesForEditor([
      {
        coverage_code: "tpl",
        state: "included",
        endorsements: [
          { code: "OPCF43", label: "Depreciation", months: "48", annotation: "Retain" },
          { code: "CUSTOM", label: "Custom endorsement" },
        ],
      },
    ]),
  );
  expect(output.find((row) => row.coverage_code === "tpl")!.endorsements).toEqual([
    { code: "CUSTOM", label: "Custom endorsement" },
  ]);
  expect(output.find((row) => row.coverage_code === "opcf_43")).toMatchObject({
    state: "included",
    notes: "48",
    endorsements: [{ code: "OPCF43", label: "Depreciation", months: "48", annotation: "Retain" }],
  });
});

it("applies mandatory ownership endorsements on load without mutating the source quote", () => {
  const source: RewriteAutoCoverage[] = [{ coverage_code: "tpl", state: "unknown" }];
  const output = rewriteCoveragesFromEditor(rewriteCoveragesForEditor(source, "financed"));
  expect(output.find((row) => row.coverage_code === "opcf_23a")!.state).toBe("included");
  expect(source).toEqual([{ coverage_code: "tpl", state: "unknown" }]);
});

it("maps imported endorsement packages from parsed Auto PDFs", () => {
  const imported = mapRewriteAutoPdf(
    {
      schema_version: 2,
      insured_name: "Fernando Cipriano",
      effective_date: "2026-10-24",
      carrier: "Aviva",
      premium: 1798,
      vehicles: [
        {
          year: 2022,
          make: "Nissan",
          model: "Frontier",
          trim: null,
          vin: "1N6ED1EK8NN671840",
          use_code: "pleasure",
          annual_km: 12000,
          class_rating: "01",
          liability_star: "9",
          collision_star: "9",
          vehicle_premium: 1798,
          coverages: [
            {
              coverage_code: "loss_of_use",
              limit_amount: 5000,
              deductible: null,
              quoted_premium: null,
              is_waived: false,
              endorsements: [],
              notes: null,
            },
            {
              coverage_code: "opcf27",
              limit_amount: 75000,
              deductible: null,
              quoted_premium: null,
              is_waived: false,
              endorsements: [],
              notes: null,
            },
          ],
          driver_roles: [],
          endorsement_packages: [
            {
              code: "PAK6",
              label: "20/27",
              items: ["20", "27"],
              coverage_codes: ["loss_of_use", "opcf27"],
              quoted_premium: 140,
            },
          ],
        },
      ],
      drivers: [],
    },
    [],
  );
  expect(imported.vehicles[0]!.endorsement_packages).toEqual([
    {
      code: "PAK6",
      label: "20/27",
      items: ["20", "27"],
      coverage_codes: ["loss_of_use", "opcf27"],
      quoted_premium: 140,
    },
  ]);
});
