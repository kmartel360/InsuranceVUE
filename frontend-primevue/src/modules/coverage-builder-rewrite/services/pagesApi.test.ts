import { afterEach, expect, it, vi } from "vite-plus/test";
import { AxiosError, type AxiosAdapter } from "axios";
import { api } from "@/services/api";
import { errorState } from "@/utils/globalErrorHandler";
import { pageFailure, pagesApi } from "./pagesApi";
import { blankPage } from "./pageDefinition";
afterEach(() => vi.restoreAllMocks());

function failure(status: number, body: Record<string, unknown>) {
  return new AxiosError("Request failed", "ERR_BAD_REQUEST", undefined, undefined, {
    status,
    statusText: "",
    headers: {},
    config: {} as never,
    data: body,
  });
}
// The shared Axios interceptor rejects every 409 with the response body and a type, not the AxiosError.
function conflict(body: Record<string, unknown>) {
  return { type: "VERSION_CONFLICT", ...body };
}

it("uses rewrite-only page endpoints and explicit version tokens", async () => {
  const get = vi.spyOn(api, "get").mockResolvedValue({ data: { success: true, data: [] } });
  const post = vi.spyOn(api, "post").mockResolvedValue({ data: { success: true, data: {} } });
  const put = vi.spyOn(api, "put").mockResolvedValue({ data: { success: true, data: {} } });
  const draft = { ...blankPage(), name: "Vehicle" };
  await pagesApi.list();
  await pagesApi.get(3);
  await pagesApi.published(3, 1);
  await pagesApi.create(draft);
  await pagesApi.save(3, 4, draft);
  await pagesApi.publish(3, 5);
  expect(get.mock.calls.map((call) => call[0])).toEqual([
    "/coverage-builder-rewrite/pages",
    "/coverage-builder-rewrite/pages/3",
    "/coverage-builder-rewrite/pages/3/versions/1",
  ]);
  expect(post).toHaveBeenNthCalledWith(1, "/coverage-builder-rewrite/pages", draft);
  expect(put).toHaveBeenCalledWith("/coverage-builder-rewrite/pages/3", { ...draft, version: 4 });
  expect(post).toHaveBeenLastCalledWith("/coverage-builder-rewrite/pages/3/publish", {
    version: 5,
  });
});

it("normalizes the component definitions resolved for each placement", async () => {
  const legacy = {
    id: 3,
    components: [
      {
        placement_id: "p",
        definition: {
          schema_version: 1,
          layout: "compact",
          sections: [
            { id: "s", title: "", columns: 1, groups: [{ id: "g", title: "", column: 1 }] },
          ],
        },
      },
    ],
  };
  vi.spyOn(api, "get").mockResolvedValue({ data: { success: true, data: legacy } });
  const page = await pagesApi.get(3);
  expect(page.components[0]!.definition.sections[0]!.groups[0]).toEqual({
    id: "g",
    title: "",
    column: 1,
    span: false,
    field_columns: 1,
    tone: "neutral",
    kind: "fields",
    fields: [],
  });
});

it("maps placement-keyed details to inline messages instead of raw ids", () => {
  const error = failure(422, {
    error: "Validation failed",
    message: "Every component must pin a published version.",
    details: { "placement-a": "Component 9 version 2 is not published.", unrelated: "ignored" },
  });
  expect(pageFailure(error, ["placement-a", "placement-b"])).toEqual({
    message: "Every component must pin a published version. See the highlighted components.",
    placements: { "placement-a": "Component 9 version 2 is not published." },
  });
});

it("explains a stale version token and a missing component list", () => {
  const stale = conflict({
    error: "Version conflict",
    message: "stale",
    details: { current_version: 5, provided_version: 4 },
  });
  expect(pageFailure(stale, []).message).toContain("Reload saved");
  const empty = failure(422, {
    message: "The page definition is invalid.",
    details: { definition: { components: ["Add at least one component before publishing."] } },
  });
  expect(pageFailure(empty, [])).toEqual({
    message: "Add at least one component before publishing.",
    placements: {},
  });
  const kind = conflict({
    message: "A published page's kind cannot change.",
    details: { kind: "standard" },
  });
  expect(pageFailure(kind, [])).toEqual({
    message: "A published page's kind cannot change.",
    placements: {},
  });
});

it("keeps placement messages from a 409 identity violation", () => {
  const identity = conflict({
    error: "Conflict",
    message: "Published placement identities cannot be reassigned.",
    details: { "placement-a": "A published placement's key and component are immutable." },
  });
  expect(pageFailure(identity, ["placement-a"])).toEqual({
    message: "Published placement identities cannot be reassigned. See the highlighted components.",
    placements: { "placement-a": "A published placement's key and component are immutable." },
  });
});

it("reads a 409 exactly as the shared interceptor delivers it", async () => {
  const adapter: AxiosAdapter = (config) =>
    Promise.reject(
      new AxiosError("Request failed", "ERR_BAD_REQUEST", config, undefined, {
        status: 409,
        statusText: "Conflict",
        headers: {},
        config,
        data: {
          success: false,
          error: "Version conflict",
          message: "stale",
          details: { current_version: 5, provided_version: 4 },
        },
      }),
    );
  const thrown = await api
    .put("/coverage-builder-rewrite/pages/3", {}, { adapter })
    .catch((error: unknown) => error);
  errorState.value = { visible: false, detail: "" };
  expect(thrown).not.toBeInstanceOf(AxiosError);
  expect(pageFailure(thrown, []).message).toContain("Reload saved");
});

it("falls back to the shared builder message for anything else", () => {
  expect(pageFailure(new Error("Network down"), [])).toEqual({
    message: "Network down",
    placements: {},
  });
});
