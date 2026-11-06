import { afterEach, expect, it, vi } from "vite-plus/test";
import { autoReferenceApi } from "./autoReferenceApi";
import { autoCoverageCatalogueApi } from "./autoCoverageCatalogueApi";

const mocks = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));
vi.mock("@/services/api", () => ({ api: mocks }));
afterEach(() => vi.resetAllMocks());

it("reads source-member history through the rewrite-owned contract", async () => {
  mocks.get.mockResolvedValue({ data: { success: true, data: null } });
  expect(await autoReferenceApi.getLatestDriverForMember(12)).toEqual({ data: null });
  expect(mocks.get).toHaveBeenCalledWith("/policy-rewrite/auto/members/12/driver-history", {
    params: undefined,
  });
  expect(mocks.post).not.toHaveBeenCalled();
});

it("preserves explicit source-history candidates", async () => {
  mocks.get.mockResolvedValue({ data: { data: null, candidates: [] } });
  expect(await autoReferenceApi.getLatestDriverForMember(12, 4)).toEqual({
    data: null,
    candidates: [],
  });
  expect(mocks.get).toHaveBeenCalledWith("/policy-rewrite/auto/members/12/driver-history", {
    params: { exclude_id: 4 },
  });
});

it("loads the rewrite-owned catalogue with explicit effective date and ownership", async () => {
  mocks.get.mockResolvedValue({ data: { success: true, data: { catalogue_version: "test" } } });
  expect(await autoCoverageCatalogueApi.get("2026-07-01", "leased")).toEqual({
    catalogue_version: "test",
  });
  expect(mocks.get).toHaveBeenCalledWith("/policy-rewrite/auto/coverage-catalogue", {
    params: { effective_date: "2026-07-01", ownership: "leased" },
  });
});
