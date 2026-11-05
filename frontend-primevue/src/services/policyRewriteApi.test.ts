import { afterEach, expect, it, vi } from "vite-plus/test";
import { policyRewriteApi } from "./policyRewriteApi";

const mocks = vi.hoisted(() => ({ post: vi.fn() }));
vi.mock("@/services/api", () => ({ api: { post: mocks.post } }));
afterEach(() => vi.resetAllMocks());

it("reuses extraction-only Applied PDF import without creating any policy records", async () => {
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
  expect(path).toBe("/auto-policy/parse-quote");
  expect(form).toBeInstanceOf(FormData);
  expect(form.get("file")).toBe(file);
  expect(options.headers["Content-Type"]).toBe("multipart/form-data");
});
