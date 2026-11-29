import type { Router } from "vue-router";

/**
 * Navigate back if Vue Router has a valid in-app previous history entry
 * (excluding transient screens like `/login` or `/new-tab`); otherwise fall back
 * to `fallbackPath` so deep-linked pages never exit the app to `about:blank`.
 */
export function goBackOr(router: Router, fallbackPath: string): void {
  const back =
    typeof window !== "undefined" ? (window.history.state?.back as string | null) : null;
  if (
    typeof back === "string" &&
    back.startsWith("/") &&
    !back.startsWith("/login") &&
    !back.startsWith("/new-tab")
  ) {
    router.back();
    return;
  }
  void router.push(fallbackPath);
}
