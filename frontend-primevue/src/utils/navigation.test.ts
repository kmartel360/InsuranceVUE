import { describe, expect, it, vi, afterEach } from "vite-plus/test";
import type { Router } from "vue-router";
import { goBackOr } from "./navigation";

function createMockRouter() {
  return {
    back: vi.fn(),
    push: vi.fn(),
  } as unknown as Router & { back: ReturnType<typeof vi.fn>; push: ReturnType<typeof vi.fn> };
}

describe("goBackOr", () => {
  const originalState = window.history.state;

  afterEach(() => {
    window.history.replaceState(originalState, "");
  });

  it("calls router.back() when Vue Router has a valid in-app previous entry", () => {
    window.history.replaceState({ back: "/rewrite-book-of-business" }, "");
    const router = createMockRouter();

    goBackOr(router, "/dashboard");

    expect(router.back).toHaveBeenCalledTimes(1);
    expect(router.push).not.toHaveBeenCalled();
  });

  it("falls back to router.push() when deep-linked with no previous history entry", () => {
    window.history.replaceState({ back: null }, "");
    const router = createMockRouter();

    goBackOr(router, "/accounts/SMITJ01");

    expect(router.back).not.toHaveBeenCalled();
    expect(router.push).toHaveBeenCalledWith("/accounts/SMITJ01");
  });

  it("falls back to router.push() when previous entry is /login or /new-tab", () => {
    for (const transientPath of ["/login", "/login?redirect=/members/101", "/new-tab"]) {
      window.history.replaceState({ back: transientPath }, "");
      const router = createMockRouter();

      goBackOr(router, "/dashboard");

      expect(router.back).not.toHaveBeenCalled();
      expect(router.push).toHaveBeenCalledWith("/dashboard");
    }
  });
});
