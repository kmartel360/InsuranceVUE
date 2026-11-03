import { isAxiosError } from "axios";
import { ref } from "vue";

export const googleReauthVisible = ref(false);

export function isGoogleReauthError(error: unknown): boolean {
  if (!isAxiosError<{ error?: string }>(error)) return false;
  const url = error.config?.url ?? "";
  const code = error.response?.data?.error;
  return (
    /\/google-(calendar|contacts)(\/|$)/.test(url) &&
    (code === "REAUTH_REQUIRED" || code === "INSUFFICIENT_SCOPE")
  );
}
