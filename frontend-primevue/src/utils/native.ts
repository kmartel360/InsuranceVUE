/**
 * Cross-platform file operations.
 *
 * Handles view (open with OS default app) and download (save to device
 * storage) for all three runtimes:
 *
 *   Browser  – standard Blob URL / anchor-click approach
 *   Tauri    – custom Rust commands (`open_file`, `download_file`)
 *   Capacitor (Android) – @capacitor/filesystem + @capacitor/share
 */

import { isTauri, openFile as tauriOpenFile, blobToBase64 } from "./tauri";

// ── Platform detection ────────────────────────────────────────────────────────

/** True when running inside a Capacitor native shell (iOS / Android). */
export function isCapacitor(): boolean {
  return (
    typeof window !== "undefined" &&
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    !!(window as any).Capacitor?.isNativePlatform()
  );
}

// ── View (open with OS default app) ──────────────────────────────────────────

/**
 * Open `blob` for viewing with the OS default application.
 * Falls back to `window.open()` in a plain browser.
 */
export async function viewNative(filename: string, blob: Blob): Promise<void> {
  if (isTauri()) {
    await tauriOpenFile(filename, blob);
    return;
  }

  if (isCapacitor()) {
    await viewWithCapacitor(filename, blob);
    return;
  }

  // Browser fallback
  const url = URL.createObjectURL(blob);
  window.open(url, "_blank");
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

async function viewWithCapacitor(filename: string, blob: Blob): Promise<void> {
  const { Filesystem, Directory } = await import("@capacitor/filesystem");
  const { Share } = await import("@capacitor/share");

  const data = await blobToBase64(blob);
  const result = await Filesystem.writeFile({
    path: filename,
    data,
    directory: Directory.Cache,
    recursive: true,
  });

  // Share sheet on Android includes "Open with" which lets the OS route to
  // the correct viewer (PDF, Word, etc.).
  await Share.share({ title: filename, files: [result.uri] });
}

// ── Download (save to device storage) ────────────────────────────────────────

/**
 * Download `blob` to device storage.
 * Returns a human-readable message describing where the file was saved,
 * or `null` for the browser (the browser handles its own download UI).
 */
export async function downloadNative(
  filename: string,
  blob: Blob,
): Promise<string | null> {
  if (isTauri()) {
    return downloadWithTauri(filename, blob);
  }

  if (isCapacitor()) {
    return downloadWithCapacitor(filename, blob);
  }

  // Browser fallback – standard anchor-click download
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
  return null;
}

async function downloadWithTauri(filename: string, blob: Blob): Promise<string> {
  const fileData = await blobToBase64(blob);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tauri = (window as any).__TAURI__ as {
    core: { invoke: (cmd: string, args: Record<string, unknown>) => Promise<string> };
  };
  const savedPath = await tauri.core.invoke("download_file", { fileName: filename, fileData });
  return `Saved to ${savedPath}`;
}

async function downloadWithCapacitor(filename: string, blob: Blob): Promise<string> {
  const { Filesystem, Directory } = await import("@capacitor/filesystem");

  const data = await blobToBase64(blob);
  await Filesystem.writeFile({
    path: filename,
    data,
    directory: Directory.Documents,
    recursive: true,
  });
  return `Saved to Documents/${filename}`;
}
