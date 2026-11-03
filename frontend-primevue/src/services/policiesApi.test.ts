import { afterEach, expect, it, vi } from "vite-plus/test";
import { policiesApi } from "./policiesApi";

const mocks = vi.hoisted(() => ({ get: vi.fn(), put: vi.fn(), post: vi.fn(), delete: vi.fn() }));
vi.mock("@/services/api", () => ({
  api: { get: mocks.get, put: mocks.put, post: mocks.post, delete: mocks.delete },
}));
afterEach(() => vi.resetAllMocks());

it("sends the loaded aggregate version when deleting a quote", async () => {
  mocks.delete.mockResolvedValue({ status: 204 });
  expect(await policiesApi.delete(643, 2)).toBeUndefined();
  expect(mocks.delete).toHaveBeenCalledWith("/policies/643", { data: { version: 2 } });
});

it("unwraps the event-update command response", async () => {
  const event = { id: 12, premium: "100" };
  mocks.put.mockResolvedValue({ data: { message: "Policy event updated successfully", event } });
  expect(await policiesApi.updateEvent(12, { premium: 100, version: 3 })).toEqual(event);
  expect(mocks.put).toHaveBeenCalledWith("/policy-events/12", { premium: 100, version: 3 });
});

it("unwraps the quote-issue command response", async () => {
  const policy = { id: 12, policy_status: "active" };
  mocks.post.mockResolvedValue({ data: { success: true, policy } });
  expect(await policiesApi.issue(12, { statement_month: "2026-01", version: 3 })).toEqual(policy);
});

it("fetches each bounded policy page while keeping the array response contract", async () => {
  const first = { id: 1, policy_number: "A" };
  const second = { id: 2, policy_number: "B" };
  mocks.get
    .mockResolvedValueOnce({
      data: { data: [first], pagination: { page: 1, pages: 2 } },
    })
    .mockResolvedValueOnce({
      data: { data: [second], pagination: { page: 2, pages: 2 } },
    });

  expect(await policiesApi.list({ customer_code: "123456" })).toEqual([first, second]);
  expect(mocks.get).toHaveBeenNthCalledWith(1, "/policies", {
    params: { customer_code: "123456", page: 1, per_page: 100 },
  });
  expect(mocks.get).toHaveBeenNthCalledWith(2, "/policies", {
    params: { customer_code: "123456", page: 2, per_page: 100 },
  });
});
