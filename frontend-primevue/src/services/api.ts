import { showApiError } from "@/utils/globalErrorHandler";
import { googleReauthVisible, isGoogleReauthError } from "@/utils/googleReauth";

import axios, { type AxiosInstance, type AxiosError, type InternalAxiosRequestConfig } from "axios";
import { Capacitor } from "@capacitor/core";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "";
const IS_NATIVE = Capacitor.isNativePlatform();

// On native (Android/iOS), cookies are not reliably sent cross-origin.
// Store the access token in localStorage and attach it as Authorization Bearer.
const NATIVE_TOKEN_KEY = "_im_access_token";
const NATIVE_REFRESH_KEY = "_im_refresh_token";

export function storeNativeTokens(accessToken: string, refreshToken?: string) {
  if (!IS_NATIVE) return;
  localStorage.setItem(NATIVE_TOKEN_KEY, accessToken);
  if (refreshToken) localStorage.setItem(NATIVE_REFRESH_KEY, refreshToken);
}

export function clearNativeTokens() {
  localStorage.removeItem(NATIVE_TOKEN_KEY);
  localStorage.removeItem(NATIVE_REFRESH_KEY);
}

export function getNativeAccessToken(): string {
  return localStorage.getItem(NATIVE_TOKEN_KEY) ?? "";
}

export function getNativeRefreshToken(): string {
  return localStorage.getItem(NATIVE_REFRESH_KEY) ?? "";
}

export const api: AxiosInstance = axios.create({
  baseURL: API_BASE_URL ? `${API_BASE_URL}/api` : "/api",
  withCredentials: true, // send httpOnly auth cookies on every request
});

/**
 * Read the CSRF token for the double-submit pattern.
 *
 * When the frontend and API are on different subdomains (e.g. app.kmartel.com
 * vs api.kmartel.com), document.cookie cannot see cookies set by the API
 * origin.  The login/refresh endpoints therefore also return the token in the
 * JSON body so we can store it in localStorage.  We prefer localStorage and
 * fall back to document.cookie for backwards compatibility with same-origin
 * deployments.
 */
function _getCsrfToken(): string {
  const fromStorage = localStorage.getItem("csrf_token");
  if (fromStorage) return fromStorage;
  return (
    document.cookie
      .split("; ")
      .find((row) => row.startsWith("csrf_token="))
      ?.split("=")[1] ?? ""
  );
}

// Attach X-CSRF-Token + X-Operator on every mutating request.
// On native: attach Authorization Bearer token (cookies not reliably sent cross-origin).
api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const method = (config.method ?? "get").toLowerCase();

  // Native: always attach the stored access token as Bearer
  if (IS_NATIVE) {
    const token = getNativeAccessToken();
    if (token) config.headers["Authorization"] = `Bearer ${token}`;
  }

  if (!["get", "head", "options"].includes(method)) {
    const csrf = _getCsrfToken();
    if (csrf) config.headers["X-CSRF-Token"] = csrf;
  }

  if (!(config.data instanceof FormData)) {
    config.headers["Content-Type"] = "application/json";
  }
  return config;
});

// ---------------------------------------------------------------------------
// 401 response interceptor — transparent access-token refresh
// ---------------------------------------------------------------------------
// Requests that arrive while a refresh is already in-flight are queued and
// retried once the refresh completes (cookies are updated server-side).
type QueueEntry = { resolve: () => void; reject: (err: unknown) => void };
let _isRefreshing = false;
let _failedQueue: QueueEntry[] = [];

function _drainQueue(err: unknown) {
  _failedQueue.forEach(({ resolve, reject }) => (err ? reject(err) : resolve()));
  _failedQueue = [];
}

type RetryConfig = InternalAxiosRequestConfig & { _retry?: boolean };

api.interceptors.response.use(
  (res) => res,
  async (error: AxiosError<{ error?: string; message?: string; errors?: unknown }>) => {
    if (isGoogleReauthError(error)) {
      googleReauthVisible.value = true;
      return Promise.reject(error);
    }

    if (
      error.response?.status === 409 &&
      error.response.data?.error === "DOCUMENT_ROW_OVERFLOW" &&
      error.config?.url?.includes("/policy-rewrite/")
    ) {
      // The generation dialog presents this as an explicit confirmation, not a version conflict.
      return Promise.reject(error);
    }

    const requestId =
      typeof error.response?.headers?.["x-request-id"] === "string"
        ? error.response.headers["x-request-id"]
        : undefined;

    if (error.response?.status === 409) {
      const url = error.config?.url ?? "";
      const data = error.response.data as Record<string, unknown> | undefined;
      const detail =
        (typeof data?.message === "string" && data.message) ||
        "This record changed. Your unsaved form input is still open; reload and review the latest record before applying it again.";
      showApiError(409, url, detail, error.response.data, requestId);
      return Promise.reject({ type: "VERSION_CONFLICT", ...error.response.data });
    }

    const originalRequest = error.config as RetryConfig;
    const url = originalRequest?.url ?? "";

    // Don't attempt refresh for login/verify/refresh endpoints or already-retried requests
    const skipRefresh =
      !error.response ||
      error.response.status !== 401 ||
      originalRequest?._retry ||
      url.includes("/auth/login") ||
      url.includes("/auth/verify") ||
      url.includes("/auth/refresh");

    if (skipRefresh) {
      // Log + toast every non-auth, non-conflict error so they surface in the UI
      const status = error.response?.status;
      if (status !== 401) {
        const data = error.response?.data as Record<string, unknown> | undefined;
        const detail: string = data?.errors
          ? JSON.stringify(data.errors)
          : ((data?.message as string) ??
            (data?.error as string) ??
            error.message ??
            "Unknown error");
        console.error(
          `[API ${status ?? "network"} error]`,
          url,
          requestId ? `(request_id=${requestId})` : "",
          error.response?.data ?? error.message,
        );
        showApiError(status, url, detail, error.response?.data, requestId);
      }
      return Promise.reject(error);
    }

    // Another refresh is already in-flight — queue this request
    if (_isRefreshing) {
      return new Promise<void>((resolve, reject) => {
        _failedQueue.push({ resolve, reject });
      }).then(() => {
        // Cookies were updated server-side; just retry — no header needed
        return api(originalRequest);
      });
    }

    originalRequest._retry = true;
    _isRefreshing = true;

    try {
      // Dynamic import avoids circular module dependency (auth.ts → api.ts → auth.ts)
      const { useAuthStore } = await import("@/stores/auth");
      const auth = useAuthStore();
      await auth.refreshAccessToken();
      _drainQueue(null);
      return api(originalRequest);
    } catch (refreshErr) {
      const { useAuthStore } = await import("@/stores/auth");
      useAuthStore().clearAuth();
      _drainQueue(refreshErr);
      return Promise.reject(refreshErr);
    } finally {
      _isRefreshing = false;
    }
  },
);
