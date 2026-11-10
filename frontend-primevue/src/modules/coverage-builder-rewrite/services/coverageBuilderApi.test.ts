import { afterEach, expect, it, vi } from "vite-plus/test";
import { api } from "@/services/api";
import { coverageBuilderApi } from "./coverageBuilderApi";
import { blankDraft } from "./definition";
afterEach(() => vi.restoreAllMocks());
it("uses rewrite-only endpoints and explicit version tokens", async () => {
  const get = vi.spyOn(api, "get").mockResolvedValue({ data: { success: true, data: [] } });
  const post = vi.spyOn(api, "post").mockResolvedValue({ data: { success: true, data: {} } });
  const put = vi.spyOn(api, "put").mockResolvedValue({ data: { success: true, data: {} } });
  const draft = { ...blankDraft(), name: "Coverage" };
  await coverageBuilderApi.list();
  await coverageBuilderApi.get(3);
  await coverageBuilderApi.published(3, 1);
  await coverageBuilderApi.create(draft);
  await coverageBuilderApi.save(3, 4, draft);
  await coverageBuilderApi.publish(3, 5);
  expect(get.mock.calls.map((call) => call[0])).toEqual([
    "/coverage-builder-rewrite/components",
    "/coverage-builder-rewrite/components/3",
    "/coverage-builder-rewrite/components/3/versions/1",
  ]);
  expect(put).toHaveBeenCalledWith("/coverage-builder-rewrite/components/3", {
    ...draft,
    version: 4,
  });
  expect(post).toHaveBeenLastCalledWith("/coverage-builder-rewrite/components/3/publish", {
    version: 5,
  });
});
