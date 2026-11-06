import { afterEach, expect, it, vi } from "vite-plus/test";
import { autoCoverageCatalogueApi } from "./autoCoverageCatalogueApi";

const mocks = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock("@/services/api", () => ({ api: { get: mocks.get } }));
afterEach(() => vi.resetAllMocks());

it("uses the shared client with the explicit effective date and ownership", async () => {
  const catalogue = { schema_version: 1, catalogue_version: "on-private-passenger-2026-07-v1" };
  mocks.get.mockResolvedValue({ data: { success: true, data: catalogue } });
  expect(await autoCoverageCatalogueApi.get("2026-07-01", "leased")).toBe(catalogue);
  expect(mocks.get).toHaveBeenCalledExactlyOnceWith("/auto-policy/coverage-catalogue", {
    params: { effective_date: "2026-07-01", ownership: "leased" },
  });
});

it("does not replace a historical effective date with today's date", async () => {
  mocks.get.mockResolvedValue({ data: { success: true, data: {} } });
  await autoCoverageCatalogueApi.get("2026-06-30");
  expect(mocks.get).toHaveBeenCalledWith("/auto-policy/coverage-catalogue", {
    params: { effective_date: "2026-06-30", ownership: "owned" },
  });
});

it("propagates errors without returning defaults or retrying", async () => {
  const error = new Error("Catalogue unavailable");
  mocks.get.mockRejectedValue(error);
  await expect(autoCoverageCatalogueApi.get("2026-07-01")).rejects.toBe(error);
  expect(mocks.get).toHaveBeenCalledTimes(1);
});
