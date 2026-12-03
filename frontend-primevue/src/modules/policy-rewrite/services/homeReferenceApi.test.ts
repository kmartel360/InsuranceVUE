import { afterEach, expect, it, vi } from "vite-plus/test";
import { homeReferenceApi, normalizeRewriteHomeContract } from "./homeReferenceApi";

const mocks = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));
vi.mock("@/services/api", () => ({ api: mocks }));
afterEach(() => vi.resetAllMocks());

it.each([{ locations: [] }, { schema_version: 2, locations: [] }])(
  "recognizes an imported Home contract with unrecorded locations: %j",
  (contract) => {
    expect(normalizeRewriteHomeContract(contract)).toEqual({ schema_version: 2, locations: [] });
  },
);

it.each([
  { locations: [], property: {} },
  { schema_version: 9, locations: [] },
  { locations: [{}] },
])("does not mistake malformed Home data for an unrecorded import: %j", (contract) => {
  expect(() => normalizeRewriteHomeContract(contract)).toThrow(
    "The saved Home contract is invalid.",
  );
});

it("parses a Home PDF through the rewrite-owned preview endpoint", async () => {
  const preview = { schema_version: 1, line_of_business: "home", policy_type: "condo" };
  mocks.post.mockResolvedValue({ data: { success: true, data: preview } });
  const file = new File(["pdf"], "condo.pdf", { type: "application/pdf" });

  expect(await homeReferenceApi.parseQuote(file)).toEqual(preview);
  expect(mocks.post).toHaveBeenCalledWith(
    "/policy-rewrite/home/parse-quote",
    expect.any(FormData),
    { headers: { "Content-Type": "multipart/form-data" } },
  );
  expect(mocks.get).not.toHaveBeenCalled();
});

it("loads the Home coverage catalogue without using legacy Home APIs", async () => {
  const catalogue = { schema_version: 1, selected_policy_type: "tenant", coverages: [] };
  mocks.get.mockResolvedValue({ data: { success: true, data: catalogue } });

  expect(await homeReferenceApi.getCoverageCatalogue("tenant")).toEqual(catalogue);
  expect(mocks.get).toHaveBeenCalledWith("/policy-rewrite/home/coverage-catalogue", {
    params: { policy_type: "tenant" },
  });
  expect(mocks.post).not.toHaveBeenCalled();
});

it("normalizes a saved single-location contract for the multi-location editor", () => {
  expect(
    normalizeRewriteHomeContract({
      schema_version: 1,
      policy_type: "tenant",
      property: { risk_address: "10 Main Street" },
      coverages: [],
    }),
  ).toEqual({
    schema_version: 2,
    locations: [
      {
        location_id: "location-1",
        policy_type: "tenant",
        property: { risk_address: "10 Main Street" },
        coverages: [],
        mortgages: [],
      },
    ],
  });
});

it("adds an empty mortgage list to saved multi-location contracts that predate mortgage details", () => {
  expect(
    normalizeRewriteHomeContract({
      schema_version: 2,
      locations: [
        {
          location_id: "location-1",
          policy_type: "homeowner",
          property: { risk_address: "10 Main Street" },
          coverages: [],
        },
      ],
    }).locations[0]?.mortgages,
  ).toEqual([]);
});

it("preserves mortgages when normalizing a v1 Home contract to v2", () => {
  const normalized = normalizeRewriteHomeContract({
    schema_version: 1,
    policy_type: "homeowner",
    property: { risk_address: "10 Main Street" },
    coverages: [],
    mortgages: [
      { name: "RBC", address: "1 Bay St", city: "Toronto", province: "ON", postal_code: "M5J 2J5" },
    ],
  });
  expect(normalized.locations[0]?.mortgages).toEqual([
    { name: "RBC", address: "1 Bay St", city: "Toronto", province: "ON", postal_code: "M5J 2J5" },
  ]);
});
