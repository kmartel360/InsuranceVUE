import type { components } from "@/api/generated/schema";
import { api } from "@/services/api";

type ApiSchemas = components["schemas"];

export type GoogleAuthUrlResponse = ApiSchemas["GoogleAuthUrlResponse"];
export type GoogleSignInStatus = ApiSchemas["GoogleSignInStatusResponse"];

export const googleAuthApi = {
  /** Public: get a Google OAuth URL for the "Sign in with Google" button (no session required) */
  getLoginUrl(): Promise<{ data: GoogleAuthUrlResponse }> {
    return api.get<GoogleAuthUrlResponse>("/auth/google/login-url");
  },

  /** Protected: get a Google OAuth URL to link the current user's account for Sign in with Google */
  getLinkUrl(): Promise<{ data: GoogleAuthUrlResponse }> {
    return api.get<GoogleAuthUrlResponse>("/auth/google/link-url");
  },

  /** Protected: whether the current user has a linked Google Sign-In identity */
  getStatus(): Promise<{ data: GoogleSignInStatus }> {
    return api.get<GoogleSignInStatus>("/auth/google/status");
  },

  /** Protected: remove the current user's linked Google Sign-In identity */
  unlink(): Promise<void> {
    return api.delete<ApiSchemas["MessageResponse"]>("/auth/google/unlink").then(() => undefined);
  },
};
