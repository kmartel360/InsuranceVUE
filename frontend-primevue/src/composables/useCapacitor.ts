/**
 * useCapacitor — thin wrappers around Capacitor plugins with web fallbacks.
 * All functions are safe to call on web (they no-op or use browser APIs).
 */
import { Capacitor } from "@capacitor/core";

export const isNative = Capacitor.isNativePlatform();

// ── Share ────────────────────────────────────────────────────────────────────
export async function shareContent(options: {
  title: string;
  text?: string;
  url?: string;
  dialogTitle?: string;
}) {
  if (!isNative) {
    // Web fallback — copy to clipboard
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
    // Web fallback — trigger browser download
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

// ── Biometrics ───────────────────────────────────────────────────────────────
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

// Credentials stored in localStorage under an obfuscated key
const CRED_KEY = "_im_saved_creds";

export function saveBiometricCredentials(email: string, password: string) {
  localStorage.setItem(CRED_KEY, btoa(JSON.stringify({ email, password })));
}

export function loadBiometricCredentials(): { email: string; password: string } | null {
  const raw = localStorage.getItem(CRED_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(atob(raw));
  } catch {
    return null;
  }
}

export function clearBiometricCredentials() {
  localStorage.removeItem(CRED_KEY);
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

// ── Status Bar ────────────────────────────────────────────────────────────────
export async function setStatusBarLight() {
  if (!isNative) return;
  const { StatusBar, Style } = await import("@capacitor/status-bar");
  await StatusBar.setOverlaysWebView({ overlay: false });
  await StatusBar.setStyle({ style: Style.Default });
  await StatusBar.setBackgroundColor({ color: "#ffffff" });
}

export async function setStatusBarDark() {
  if (!isNative) return;
  const { StatusBar, Style } = await import("@capacitor/status-bar");
  await StatusBar.setOverlaysWebView({ overlay: false });
  await StatusBar.setStyle({ style: Style.Dark });
  await StatusBar.setBackgroundColor({ color: "#1e293b" });
}

// ── Splash Screen ─────────────────────────────────────────────────────────────
export async function hideSplashScreen() {
  if (!isNative) return;
  const { SplashScreen } = await import("@capacitor/splash-screen");
  await SplashScreen.hide({ fadeOutDuration: 300 });
}
