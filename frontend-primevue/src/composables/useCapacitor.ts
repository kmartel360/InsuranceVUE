/**
 * useCapacitor — thin wrappers around Capacitor 8 plugins with safe web fallbacks.
 * All functions are safe to call on web (they no-op or use standard browser APIs).
 */
import { Capacitor } from "@capacitor/core";
import type { Router } from "vue-router";
import { getNativeRefreshToken } from "@/services/api";

export const isNative = Capacitor.isNativePlatform();

// Purge legacy insecure plaintext credential storage from older builds.
const LEGACY_CRED_KEY = "_im_saved_creds";
const BIOMETRIC_OPT_IN_KEY = "_im_biometric_enabled";
try {
  localStorage.removeItem(LEGACY_CRED_KEY);
} catch {
  // Storage unavailable
}

// ── Share ────────────────────────────────────────────────────────────────────
export async function shareContent(options: {
  title: string;
  text?: string;
  url?: string;
  dialogTitle?: string;
}) {
  if (!isNative) {
    const text = [options.title, options.text, options.url].filter(Boolean).join("\n");
    await navigator.clipboard.writeText(text).catch(() => {});
    return;
  }
  const { Share } = await import("@capacitor/share");
  await Share.share(options);
}

// ── Filesystem ───────────────────────────────────────────────────────────────
export async function saveFileToDevice(
  filename: string,
  base64Data: string,
  mimeType = "application/octet-stream",
): Promise<string | null> {
  if (!isNative) {
    const link = document.createElement("a");
    link.href = `data:${mimeType};base64,${base64Data}`;
    link.download = filename;
    link.click();
    return null;
  }
  const { Filesystem, Directory } = await import("@capacitor/filesystem");
  const result = await Filesystem.writeFile({
    path: filename,
    data: base64Data,
    directory: Directory.Documents,
    recursive: true,
  });
  return result.uri;
}

export async function readFileFromDevice(path: string): Promise<string | null> {
  if (!isNative) return null;
  const { Filesystem, Directory } = await import("@capacitor/filesystem");
  const result = await Filesystem.readFile({ path, directory: Directory.Documents });
  return result.data as string;
}

// ── Biometrics (refresh-token backed, never stores raw passwords) ────────────
export async function isBiometricsAvailable(): Promise<boolean> {
  if (!isNative) return false;
  try {
    const { BiometricAuth } = await import("@aparajita/capacitor-biometric-auth");
    const info = await BiometricAuth.checkBiometry();
    return info.isAvailable;
  } catch {
    return false;
  }
}

export async function authenticateWithBiometrics(
  reason = "Verify your identity",
): Promise<boolean> {
  if (!isNative) return false;
  try {
    const { BiometricAuth } = await import("@aparajita/capacitor-biometric-auth");
    await BiometricAuth.authenticate({
      reason,
      cancelTitle: "Cancel",
      allowDeviceCredential: true,
      iosFallbackTitle: "Use Passcode",
      androidTitle: "InsureManager",
      androidSubtitle: reason,
    });
    return true;
  } catch {
    return false;
  }
}

export function isBiometricUnlockEnabled(): boolean {
  if (!isNative) return false;
  try {
    return localStorage.getItem(BIOMETRIC_OPT_IN_KEY) === "true" && !!getNativeRefreshToken();
  } catch {
    return false;
  }
}

export function enableBiometricUnlock(): void {
  if (!isNative) return;
  try {
    localStorage.setItem(BIOMETRIC_OPT_IN_KEY, "true");
  } catch {
    // Storage unavailable
  }
}

export function disableBiometricUnlock(): void {
  try {
    localStorage.removeItem(BIOMETRIC_OPT_IN_KEY);
    localStorage.removeItem(LEGACY_CRED_KEY);
  } catch {
    // Storage unavailable
  }
}

// ── Haptics ───────────────────────────────────────────────────────────────────
export async function hapticSuccess() {
  if (!isNative) return;
  const { Haptics, ImpactStyle } = await import("@capacitor/haptics");
  await Haptics.impact({ style: ImpactStyle.Light });
}

export async function hapticWarning() {
  if (!isNative) return;
  const { Haptics, ImpactStyle } = await import("@capacitor/haptics");
  await Haptics.impact({ style: ImpactStyle.Medium });
}

export async function hapticError() {
  if (!isNative) return;
  const { Haptics } = await import("@capacitor/haptics");
  await Haptics.vibrate({ duration: 200 });
}

// ── Status Bar (Design Language v2.0 surfaces) ────────────────────────────────
export async function setStatusBarLight() {
  if (!isNative) return;
  const { StatusBar, Style } = await import("@capacitor/status-bar");
  await StatusBar.setOverlaysWebView({ overlay: false });
  await StatusBar.setStyle({ style: Style.Light });
  await StatusBar.setBackgroundColor({ color: "#ffffff" });
}

export async function setStatusBarDark() {
  if (!isNative) return;
  const { StatusBar, Style } = await import("@capacitor/status-bar");
  await StatusBar.setOverlaysWebView({ overlay: false });
  await StatusBar.setStyle({ style: Style.Dark });
  await StatusBar.setBackgroundColor({ color: "#09090b" });
}

// ── Splash Screen ─────────────────────────────────────────────────────────────
export async function hideSplashScreen() {
  if (!isNative) return;
  const { SplashScreen } = await import("@capacitor/splash-screen");
  await SplashScreen.hide({ fadeOutDuration: 300 });
}

// ── Android Hardware / Gesture Back Button ───────────────────────────────────
const ROOT_ROUTES = new Set(["/dashboard", "/login", "/"]);

export async function registerAndroidBackButton(router: Router) {
  if (!isNative || Capacitor.getPlatform() !== "android") return;
  const { App } = await import("@capacitor/app");
  await App.addListener("backButton", ({ canGoBack }) => {
    // 1. If a PrimeVue dialog or drawer is open, close it first instead of navigating.
    const closeBtn = document.querySelector<HTMLButtonElement>(
      ".p-dialog-mask .p-dialog-close-button, .p-drawer-mask .p-drawer-close-button",
    );
    if (closeBtn) {
      closeBtn.click();
      return;
    }

    // 2. Navigate back inside the SPA when not on a root screen.
    const currentPath = router.currentRoute.value.path;
    if (canGoBack && !ROOT_ROUTES.has(currentPath)) {
      router.back();
      return;
    }

    // 3. On root screens, minimize instead of force-exiting.
    void App.minimizeApp();
  });
}
