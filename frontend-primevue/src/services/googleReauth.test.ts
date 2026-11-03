import { beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { AxiosError, type AxiosAdapter, type InternalAxiosRequestConfig } from "axios";
import { api } from "./api";
import { errorState } from "@/utils/globalErrorHandler";
import { googleReauthVisible, isGoogleReauthError } from "@/utils/googleReauth";

const auth = vi.hoisted(() => ({
  refreshAccessToken: vi.fn().mockResolvedValue(undefined),
  clearAuth: vi.fn(),
}));
vi.mock("@/stores/auth", () => ({ useAuthStore: () => auth }));

function failure(config: InternalAxiosRequestConfig, status: number, code: string) {
  return new AxiosError("Request failed", undefined, config, undefined, {
    status,
    statusText: "Failed",
    headers: {},
    config,
    data: { success: false, error: code },
  });
}

beforeEach(() => {
  googleReauthVisible.value = false;
  errorState.value = { visible: false, detail: "" };
  vi.clearAllMocks();
});

describe("Google reauthorization interceptor", () => {
  it.each([
    ["/google-calendar/events", 403, "REAUTH_REQUIRED"],
    ["/google-contacts/sync", 403, "REAUTH_REQUIRED"],
    ["/google-contacts/1/sync", 403, "INSUFFICIENT_SCOPE"],
    ["/google-calendar/events", 401, "REAUTH_REQUIRED"],
  ])("shows recovery for %s without refreshing the app session", async (url, status, code) => {
    const adapter = vi.fn<AxiosAdapter>(async (config) => {
      throw failure(config, status, code);
    });

    await expect(api.get(url, { adapter })).rejects.toBeInstanceOf(AxiosError);

    expect(googleReauthVisible.value).toBe(true);
    expect(errorState.value.visible).toBe(false);
    expect(adapter).toHaveBeenCalledTimes(1);
    expect(auth.refreshAccessToken).not.toHaveBeenCalled();
    expect(auth.clearAuth).not.toHaveBeenCalled();
  });

  it("coalesces concurrent failures into one recovery state", async () => {
    const adapter: AxiosAdapter = async (config) => {
      throw failure(config, 403, "REAUTH_REQUIRED");
    };
    await Promise.allSettled([
      api.get("/google-calendar/events", { adapter }),
      api.post("/google-contacts/sync", {}, { adapter }),
    ]);
    expect(googleReauthVisible.value).toBe(true);
    expect(errorState.value.visible).toBe(false);
  });

  it("preserves the generic error dialog for unrelated Google failures", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    const adapter: AxiosAdapter = async (config) => {
      throw failure(config, 500, "temporarily_unavailable");
    };
    await expect(api.get("/google-calendar/events", { adapter })).rejects.toBeInstanceOf(
      AxiosError,
    );
    expect(googleReauthVisible.value).toBe(false);
    expect(errorState.value.visible).toBe(true);
    vi.restoreAllMocks();
  });

  it("still refreshes expired InsureManager sessions", async () => {
    const adapter = vi
      .fn<AxiosAdapter>()
      .mockImplementationOnce(async (config) => {
        throw failure(config, 401, "Authentication required");
      })
      .mockImplementationOnce(async (config) => ({
        config,
        status: 200,
        statusText: "OK",
        headers: {},
        data: { success: true },
      }));
    await expect(api.get("/google-calendar/events", { adapter })).resolves.toMatchObject({
      status: 200,
    });
    expect(auth.refreshAccessToken).toHaveBeenCalledOnce();
    expect(auth.clearAuth).not.toHaveBeenCalled();
    expect(googleReauthVisible.value).toBe(false);
  });

  it("does not mistake errors outside Google integrations for reauthorization", () => {
    expect(isGoogleReauthError(new Error("invalid_grant"))).toBe(false);
    const config = { url: "/accounts" } as InternalAxiosRequestConfig;
    expect(isGoogleReauthError(failure(config, 403, "REAUTH_REQUIRED"))).toBe(false);
  });
});
