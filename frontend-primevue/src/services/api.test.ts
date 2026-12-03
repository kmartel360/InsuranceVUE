import { beforeEach, describe, expect, it } from "vite-plus/test";
import { AxiosError, AxiosHeaders, type InternalAxiosRequestConfig } from "axios";
import { api } from "./api";
import { errorState } from "@/utils/globalErrorHandler";

function makeAxiosError(status: number, data: Record<string, unknown>, url = "/test"): AxiosError {
  const config = {
    url,
    headers: new AxiosHeaders(),
  } as InternalAxiosRequestConfig;
  return new AxiosError("Request failed", "ERR_BAD_REQUEST", config, undefined, {
    status,
    statusText: String(status),
    headers: { "x-request-id": "req-123" },
    config,
    data,
  });
}

function getRejectedHandler() {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const handlers = (api.interceptors.response as any).handlers as Array<{
    rejected?: (err: unknown) => Promise<unknown>;
  }>;
  const handler = handlers.find((h) => typeof h?.rejected === "function")?.rejected;
  if (!handler) throw new Error("Response error interceptor not registered");
  return handler;
}

describe("api response interceptor", () => {
  beforeEach(() => {
    errorState.value = { visible: false, detail: "" };
  });

  it("classifies 409 with error 'Version conflict' as VERSION_CONFLICT", async () => {
    const rejected = getRejectedHandler();
    const err = makeAxiosError(409, {
      success: false,
      error: "Version conflict",
      message: "The record changed.",
      current_version: 3,
      provided_version: 2,
    });

    await expect(rejected(err)).rejects.toMatchObject({
      type: "VERSION_CONFLICT",
      current_version: 3,
    });
    expect(errorState.value.visible).toBe(true);
    expect(errorState.value.isVersionConflict).toBe(true);
    expect(errorState.value.status).toBe(409);
  });

  it("preserves AxiosError and hides 'Record Changed' banner for non-version 409 domain conflicts", async () => {
    const rejected = getRejectedHandler();
    const err = makeAxiosError(409, {
      success: false,
      error: "Category in use",
      message: "Cannot delete a category referenced by documents.",
    });

    await expect(rejected(err)).rejects.toBe(err);
    expect(errorState.value.visible).toBe(true);
    expect(errorState.value.isVersionConflict).toBe(false);
    expect(errorState.value.detail).toBe("Cannot delete a category referenced by documents.");
  });

  it("surfaces FastAPI 422 validation details in ApiErrorDialog", async () => {
    const rejected = getRejectedHandler();
    const err = makeAxiosError(422, {
      success: false,
      error: "Validation failed",
      message: "Invalid request parameters.",
      details: { email: ["Enter a valid email address."] },
    });

    await expect(rejected(err)).rejects.toBe(err);
    expect(errorState.value.visible).toBe(true);
    expect(errorState.value.detail).toContain("Enter a valid email address.");
  });
});
