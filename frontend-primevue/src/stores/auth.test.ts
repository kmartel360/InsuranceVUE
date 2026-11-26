import { beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { createPinia, setActivePinia } from "pinia";
import { useAuthStore } from "./auth";

const apiGet = vi.fn();
const apiPost = vi.fn();

vi.mock("@/services/api", () => ({
  api: {
    get: (...args: unknown[]) => apiGet(...args),
    post: (...args: unknown[]) => apiPost(...args),
  },
  storeNativeTokens: vi.fn(),
  clearNativeTokens: vi.fn(),
  getNativeRefreshToken: vi.fn(() => ""),
}));
vi.mock("@/utils/datetime", () => ({
  loadAppTimezone: vi.fn().mockResolvedValue(undefined),
}));
vi.mock("@capacitor/core", () => ({
  Capacitor: { isNativePlatform: () => false },
}));

describe("useAuthStore.init session restoration", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    localStorage.clear();
    apiGet.mockReset();
    apiPost.mockReset();
  });

  it("refreshes an expired access token via the persistent refresh cookie on page load", async () => {
    const user = {
      id: 1,
      email: "broker@example.com",
      username: "broker",
      is_admin: false,
      brokerage_id: 1,
      branch_id: 1,
      roles: [],
    };
    apiGet
      .mockRejectedValueOnce({ response: { status: 401 } })
      .mockResolvedValueOnce({ data: { user, csrf_token: "fresh-csrf" } });
    apiPost.mockResolvedValueOnce({ data: { csrf_token: "fresh-csrf" } });

    const auth = useAuthStore();
    await auth.init();

    expect(apiPost).toHaveBeenCalledWith("/auth/refresh", {});
    expect(apiGet).toHaveBeenCalledTimes(2);
    expect(auth.isAuthenticated).toBe(true);
    expect(auth.user?.email).toBe("broker@example.com");
    expect(localStorage.getItem("csrf_token")).toBe("fresh-csrf");
    expect(localStorage.getItem("operator")).toBe("broker@example.com");
  });

  it("clears auth cleanly when both verify and refresh return 401", async () => {
    apiGet.mockRejectedValueOnce({ response: { status: 401 } });
    apiPost.mockRejectedValueOnce({ response: { status: 401 } });

    const auth = useAuthStore();
    await auth.init();

    expect(apiPost).toHaveBeenCalledWith("/auth/refresh", {});
    expect(auth.isAuthenticated).toBe(false);
    expect(auth.user).toBeNull();
  });
});
