import { defineStore } from "pinia";
import { api } from "@/services/api";
import { useTabStore } from "@/stores/tabs";
import { loadAppTimezone } from "@/utils/datetime";
import { clearRecentClients } from "@/utils/recentClients";

interface User {
  id: number;
  email: string;
  username: string;
  is_admin: boolean;
  brokerage_id: number | null;
  branch_id: number | null;
  roles: { id: number; name: string }[];
  permissions?: string[];
  effective_scope?: string;
}

interface AuthState {
  user: User | null;
  _initPromise: Promise<void> | null;
}

export const useAuthStore = defineStore("auth", {
  state: (): AuthState => ({
    user: null,
    _initPromise: null,
  }),

  getters: {
    isAuthenticated: (state) => !!state.user,
    isAdmin: (state) =>
      Boolean(
        state.user?.is_admin ||
          state.user?.roles?.some((r) => r.name.toLowerCase() === "admin"),
      ),
    permissions: (state): string[] => state.user?.permissions ?? [],
    hasPermission:
      (state) =>
      (permissionKey: string): boolean => {
        if (!state.user) return false;
        if (
          state.user.is_admin ||
          state.user.roles?.some((r) => r.name.toLowerCase() === "admin")
        ) {
          return true;
        }
        return (state.user.permissions ?? []).includes(permissionKey);
      },
    canManageOwned:
      (state) =>
      (permissionKey: string, writingUserId?: number | null): boolean => {
        if (!state.user) return false;
        if (
          state.user.is_admin ||
          state.user.roles?.some((r) => r.name.toLowerCase() === "admin")
        ) {
          return true;
        }
        const strictFinancialKeys = new Set([
          "policies.confirm_financials",
          "policies.edit_transactions",
          "policies.edit_policy_number",
        ]);
        if (strictFinancialKeys.has(permissionKey)) {
          return (state.user.permissions ?? []).includes(permissionKey);
        }
        if (writingUserId != null && state.user.id === writingUserId) {
          return true;
        }
        return (state.user.permissions ?? []).includes(permissionKey);
      },
  },

  actions: {
    /**
     * Called once on first navigation. Verifies the stored cookie against the
     * backend and loads the user object. Subsequent calls return the same
     * cached promise so only one request is ever made.
     */
    init(): Promise<void> {
      if (!this._initPromise) {
        this._initPromise = this._verify();
      }
      return this._initPromise;
    },

    _applyVerifiedSession(data: { user: User; csrf_token?: string }) {
      this.user = data.user;
      // Sync the CSRF token on every page load / session restore.
      // The server reads it from its own cookie and returns it in the body
      // so cross-origin JS can store it for the double-submit pattern.
      if (data.csrf_token) localStorage.setItem("csrf_token", data.csrf_token);
      if (data.user?.email) localStorage.setItem("operator", data.user.email);
      try {
        useTabStore().pruneUnauthorizedTabs(this.isAdmin, (perm) => this.hasPermission(perm));
      } catch {
        // Pinia store unavailable in isolated unit tests
      }
      void loadAppTimezone(); // fire-and-forget — non-blocking
    },

    async _verify(): Promise<void> {
      try {
        const { data } = await api.get("/auth/verify");
        this._applyVerifiedSession(data);
        return;
      } catch (err: unknown) {
        // When access_token expires (e.g. after 1h or overnight), a persistent
        // refresh_token cookie from "Remember me" may still be valid. Attempt a
        // single silent refresh before sending the user back to /login.
        const status = (err as { response?: { status?: number } })?.response?.status;
        if (status === 401) {
          try {
            await this.refreshAccessToken();
            const { data } = await api.get("/auth/verify");
            this._applyVerifiedSession(data);
            return;
          } catch {
            // No valid refresh cookie/token — fall through to clearAuth
          }
        }
        // No valid cookie or token — clear state silently
        this.clearAuth();
      }
    },

    async login(email: string, password: string, rememberMe = true) {
      const { data } = await api.post("/auth/login", {
        email,
        password,
        remember_me: rememberMe,
        include_tokens: false,
      });
      this.user = data.user;
      localStorage.setItem("operator", data.user.email);
      if (data.csrf_token) localStorage.setItem("csrf_token", data.csrf_token);
      try {
        useTabStore().pruneUnauthorizedTabs(this.isAdmin, (perm) => this.hasPermission(perm));
      } catch {
        // Pinia store unavailable in isolated unit tests
      }
      void loadAppTimezone(); // fire-and-forget — non-blocking
    },

    async logout() {
      try {
        await api.post("/auth/logout");
      } catch {
        // Ignore — clear locally regardless
      } finally {
        this.clearAuth();
      }
    },

    /** Exchange the stored refresh cookie for a new access + refresh cookie pair. */
    async refreshAccessToken(): Promise<void> {
      const { data } = await api.post("/auth/refresh", {});
      if (data.csrf_token) localStorage.setItem("csrf_token", data.csrf_token);
    },

    clearAuth() {
      this.user = null;
      this._initPromise = null;
      try {
        useTabStore().reset(true);
      } catch {
        // Pinia store unavailable in isolated unit tests
      }
      clearRecentClients();
      localStorage.removeItem("operator");
      localStorage.removeItem("csrf_token");
      localStorage.removeItem("gcal_state");
    },
  },
});
