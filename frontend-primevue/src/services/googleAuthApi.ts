import { api } from "@/services/api";

export interface GoogleSignInStatus {
  linked: boolean;
  email: string | null;
}

export const googleAuthApi = {
  /** Public: get a Google OAuth URL for the "Sign in with Google" button (no session required) */
  getLoginUrl(): Promise<{ data: { auth_url: string } }> {
    return api.get("/auth/google/login-url");
  },

  /** Protected: get a Google OAuth URL to link the current user's account for Sign in with Google */
  getLinkUrl(): Promise<{ data: { auth_url: string } }> {
    return api.get("/auth/google/link-url");
  },

  /** Protected: whether the current user has a linked Google Sign-In identity */
  getStatus(): Promise<{ data: GoogleSignInStatus }> {
    return api.get("/auth/google/status");
  },

  /** Protected: remove the current user's linked Google Sign-In identity */
  unlink(): Promise<void> {
    return api.delete("/auth/google/unlink");
  },
};
