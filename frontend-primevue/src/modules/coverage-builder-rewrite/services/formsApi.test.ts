import { afterEach, expect, it, vi } from "vite-plus/test";
import { AxiosError, type AxiosAdapter } from "axios";
import { api } from "@/services/api";
import { errorState } from "@/utils/globalErrorHandler";
import { formFailure, formsApi } from "./formsApi";
import { blankForm } from "./formDefinition";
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

it("uses rewrite-only form endpoints and explicit version tokens", async () => {
  const get = vi.spyOn(api, "get").mockResolvedValue({ data: { success: true, data: [] } });
  const post = vi.spyOn(api, "post").mockResolvedValue({ data: { success: true, data: {} } });
  const put = vi.spyOn(api, "put").mockResolvedValue({ data: { success: true, data: {} } });
  const draft = { ...blankForm(), name: "Home" };
  await formsApi.list();
  await formsApi.get(3);
  await formsApi.published(3, 1);
  await formsApi.create(draft);
  await formsApi.save(3, 4, draft);
  await formsApi.publish(3, 5);
  expect(get.mock.calls.map((call) => call[0])).toEqual([
    "/coverage-builder-rewrite/forms",
    "/coverage-builder-rewrite/forms/3",
    "/coverage-builder-rewrite/forms/3/versions/1",
  ]);
  expect(post).toHaveBeenNthCalledWith(1, "/coverage-builder-rewrite/forms", draft);
  expect(put).toHaveBeenCalledWith("/coverage-builder-rewrite/forms/3", { ...draft, version: 4 });
  expect(post).toHaveBeenLastCalledWith("/coverage-builder-rewrite/forms/3/publish", {
    version: 5,
  });
});

it("maps placement-keyed details to inline messages instead of raw ids", () => {
  const error = failure(422, {
    error: "Validation failed",
    message: "Every page must pin a published version.",
    details: { "placement-a": "Page 9 version 2 is not published.", unrelated: "ignored" },
  });
  expect(formFailure(error, ["placement-a", "placement-b"])).toEqual({
    message: "Every page must pin a published version. See the highlighted pages.",
    placements: { "placement-a": "Page 9 version 2 is not published." },
  });
});

it("keeps every involved page's message when a component is placed twice", () => {
  const error = failure(422, {
    message: "A form can place each component only once.",
    details: {
      "placement-a": '"Dwelling" is also on "Water damage".',
      "placement-b": '"Dwelling" is also on "Roof".',
    },
  });
  expect(formFailure(error, ["placement-a", "placement-b"])).toEqual({
    message: "A form can place each component only once. See the highlighted pages.",
    placements: {
      "placement-a": '"Dwelling" is also on "Water damage".',
      "placement-b": '"Dwelling" is also on "Roof".',
    },
  });
});

it("explains a stale version token and a form with no regular pages", () => {
  const stale = conflict({
    error: "Version conflict",
    message: "stale",
    details: { current_version: 5, provided_version: 4 },
  });
  expect(formFailure(stale, []).message).toContain("Reload saved");
  const empty = failure(422, {
    message: "The form definition is invalid.",
    details: { definition: { pages: ["Add at least one page before publishing."] } },
  });
  expect(formFailure(empty, [])).toEqual({
    message: "Add at least one page before publishing.",
    placements: {},
  });
});

it("reads the limit message of either list", () => {
  const regular = failure(422, {
    details: { definition: { pages: ["A form may contain at most 50 pages."] } },
  });
  expect(formFailure(regular, []).message).toBe("A form may contain at most 50 pages.");
  const specialty = failure(422, {
    details: {
      definition: { specialty_pages: ["A form may offer at most 50 specialty pages."] },
    },
  });
  expect(formFailure(specialty, []).message).toBe("A form may offer at most 50 specialty pages.");
});

it("keeps placement messages from a 409 identity violation", () => {
  const identity = conflict({
    error: "Version conflict",
    message: "Published placement identities cannot be reassigned.",
    details: {
      "placement-a":
        "A published placement's key and page are immutable. Add a new placement instead.",
    },
  });
  expect(formFailure(identity, ["placement-a"])).toEqual({
    message: "Published placement identities cannot be reassigned. See the highlighted pages.",
    placements: {
      "placement-a":
        "A published placement's key and page are immutable. Add a new placement instead.",
    },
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
    .put("/coverage-builder-rewrite/forms/3", {}, { adapter })
    .catch((error: unknown) => error);
  errorState.value = { visible: false, detail: "" };
  expect(thrown).not.toBeInstanceOf(AxiosError);
  expect(formFailure(thrown, []).message).toContain("Reload saved");
});

it("falls back to the shared builder message for anything else", () => {
  expect(formFailure(new Error("Network down"), [])).toEqual({
    message: "Network down",
    placements: {},
  });
  expect(formFailure(failure(500, { details: ["unexpected"] }), []).message).toContain(
    "unexpected",
  );
});
