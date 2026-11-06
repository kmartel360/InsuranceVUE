import { afterEach, expect, it, vi } from "vite-plus/test";
import { testAccountResetApi, type TestAccountResetPreview } from "./testAccountResetApi";

const mocks = vi.hoisted(() => ({ get: vi.fn(), put: vi.fn(), delete: vi.fn(), post: vi.fn() }));
vi.mock("@/services/api", () => ({ api: mocks }));
afterEach(() => vi.resetAllMocks());

it("inspects and explicitly marks test data with the loaded version and confirmation", async () => {
  const state = { enabled: false, is_test_data: false, version: 7, preview: null };
  mocks.get.mockResolvedValue({ data: { success: true, data: state } });
  expect(await testAccountResetApi.inspect("123456")).toEqual(state);
  expect(mocks.get).toHaveBeenCalledWith("/accounts/123456/test-reset");
  mocks.put.mockResolvedValue({ data: { data: { is_test_data: true, version: 8 } } });
  expect(await testAccountResetApi.mark("123456", 7, "123456", true)).toEqual({
    is_test_data: true,
    version: 8,
  });
  expect(mocks.put).toHaveBeenCalledWith("/accounts/123456/test-reset", {
    version: 7,
    confirmation_code: "123456",
    is_test_data: true,
  });
});

it("deletes only with the reviewed preview token and preserves pending cleanup outcomes", async () => {
  const preview: TestAccountResetPreview = {
    customer_code: "123456",
    account_name: "Fake",
    version: 8,
    preview_token: "b".repeat(64),
    counts: {},
    preserved_member_ids: [],
    file_count: 0,
    file_bytes: 0,
  };
  const result = { reset_id: "receipt", cleanup_pending: true };
  mocks.delete.mockResolvedValue({ status: 202, data: { success: true, data: result } });
  expect(await testAccountResetApi.reset("123456", preview, "123456")).toEqual(result);
  expect(mocks.delete).toHaveBeenCalledWith("/accounts/123456/test-reset", {
    data: { version: 8, preview_token: preview.preview_token, confirmation_code: "123456" },
  });
});

it("lists and retries cleanup using the surviving reset receipt", async () => {
  mocks.get.mockResolvedValue({ data: { data: [{ reset_id: "receipt" }] } });
  expect(await testAccountResetApi.pending()).toEqual([{ reset_id: "receipt" }]);
  expect(mocks.get).toHaveBeenCalledWith("/test-account-resets/pending");
  mocks.post.mockResolvedValue({ data: { data: { reset_id: "receipt", cleanup_pending: false } } });
  expect(await testAccountResetApi.retry("receipt")).toEqual({
    reset_id: "receipt",
    cleanup_pending: false,
  });
  expect(mocks.post).toHaveBeenCalledWith("/test-account-resets/receipt/cleanup");
});
