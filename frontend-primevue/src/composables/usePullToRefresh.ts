/**
 * usePullToRefresh — touch-based pull-to-refresh for mobile touch browsers.
 *
 * Usage:
 *   AppLayout calls `usePullToRefresh(mainElRef)` once in setup.
 *   Individual pages call `onPullToRefresh(() => myLoadFn())` to register
 *   a per-page refresh handler; it auto-clears on unmount.
 *
 *   If no page handler is registered, pulls trigger a full route re-mount.
 */
import { ref, onActivated, onDeactivated, onMounted, onUnmounted, type Ref } from "vue";
import { useRouter } from "vue-router";

// ── Shared reactive state ─────────────────────────────────────────────────────
export const isPulling = ref(false);
export const pullPx = ref(0); // actual translate px (capped at THRESHOLD+16)
export const isRefreshing = ref(false);

const THRESHOLD = 64; // px needed to trigger refresh
const MAX_PULL = THRESHOLD + 20; // max visual pull before it stops stretching

// ── Per-page refresh handler ──────────────────────────────────────────────────
const _pageHandler = ref<(() => void | Promise<void>) | null>(null);

/**
 * Register a refresh callback for the current page.
 * Automatically re-binds on `<keep-alive>` activation and clears on deactivation/unmount.
 */
export function onPullToRefresh(handler: () => void | Promise<void>) {
  _pageHandler.value = handler;
  onActivated(() => {
    _pageHandler.value = handler;
  });
  onDeactivated(() => {
    if (_pageHandler.value === handler) _pageHandler.value = null;
  });
  onUnmounted(() => {
    if (_pageHandler.value === handler) _pageHandler.value = null;
  });
}

// ── AppLayout calls this once ─────────────────────────────────────────────────
export function usePullToRefresh(mainElRef: Ref<HTMLElement | null>) {
  const router = useRouter();
  let detachListeners: (() => void) | null = null;

  onMounted(() => {
    const el = mainElRef.value;
    if (!el) return;
    const scrollEl: HTMLElement = el;

    let startX = 0;
    let startY = 0;
    let startScrollTop = 0;
    let active = false;

    function hasScrolledInnerContainer(target: EventTarget | null): boolean {
      let node = target instanceof HTMLElement ? target : null;
      while (node && node !== scrollEl) {
        if (node.scrollTop > 0) return true;
        node = node.parentElement;
      }
      return false;
    }

    function onTouchStart(e: TouchEvent) {
      if (isRefreshing.value || e.touches.length !== 1) return;
      startScrollTop = scrollEl.scrollTop;
      // Only arm if at (or very near) the top of both <main>, the document,
      // and any inner scrollable container under the finger.
      if (startScrollTop > 4 || window.scrollY > 0 || hasScrolledInnerContainer(e.target)) return;
      startX = e.touches[0]!.clientX;
      startY = e.touches[0]!.clientY;
      active = true;
    }

    function onTouchMove(e: TouchEvent) {
      if (!active || isRefreshing.value || e.touches.length !== 1) {
        active = false;
        isPulling.value = false;
        pullPx.value = 0;
        return;
      }
      const dx = e.touches[0]!.clientX - startX;
      const dy = e.touches[0]!.clientY - startY;
      if (
        dy <= 0 ||
        Math.abs(dx) > Math.abs(dy) ||
        scrollEl.scrollTop > 2 ||
        window.scrollY > 0
      ) {
        // Scrolling up, swiping horizontally, or content scrolled — cancel pull
        active = false;
        isPulling.value = false;
        pullPx.value = 0;
        return;
      }
      // Dampen: half speed, capped at MAX_PULL
      const visual = Math.min(dy * 0.5, MAX_PULL);
      if (visual > 6) {
        e.preventDefault(); // block native scroll bounce
        isPulling.value = true;
        pullPx.value = visual;
      }
    }

    async function onTouchEnd() {
      if (!active) return;
      active = false;

      if (pullPx.value >= THRESHOLD) {
        isPulling.value = false;
        pullPx.value = 0;
        isRefreshing.value = true;
        try {
          if (_pageHandler.value) {
            await _pageHandler.value();
          } else {
            await router.go(0);
          }
        } finally {
          setTimeout(() => {
            isRefreshing.value = false;
          }, 500);
        }
      } else {
        isPulling.value = false;
        pullPx.value = 0;
      }
    }

    scrollEl.addEventListener("touchstart", onTouchStart, { passive: true });
    scrollEl.addEventListener("touchmove", onTouchMove, { passive: false });
    scrollEl.addEventListener("touchend", onTouchEnd, { passive: true });

    detachListeners = () => {
      scrollEl.removeEventListener("touchstart", onTouchStart);
      scrollEl.removeEventListener("touchmove", onTouchMove);
      scrollEl.removeEventListener("touchend", onTouchEnd);
    };
  });

  onUnmounted(() => {
    detachListeners?.();
    detachListeners = null;
  });

  return { isPulling, pullPx, isRefreshing };
}
