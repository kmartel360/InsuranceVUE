/**
 * Cross-platform file operations for viewing (opening in default viewer / browser tab)
 * and downloading generated documents or attachments.
 *
 * Delegates native Windows & Android operations to `@/utils/platform` when running
 * inside the unified Tauri v2 shell, and falls back to standard browser Blob APIs on web.
 */
import { downloadNativeFile, isTauri, openNativeFile } from "@/utils/platform";

/**
 * Open `blob` for viewing with the OS default application (Tauri Windows/Android)
 * or in a new browser tab on web.
 */
export async function viewNative(filename: string, blob: Blob): Promise<void> {
  if (isTauri()) {
    await openNativeFile(filename, blob);
    return;
  }

  const url = URL.createObjectURL(blob);
  window.open(url, "_blank");
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

/**
 * Download `blob` to device storage (Downloads folder in Tauri Windows/Android,
 * or standard browser anchor download on web).
 * Returns a human-readable message when saved natively, or `null` in the browser.
 */
export async function downloadNative(filename: string, blob: Blob): Promise<string | null> {
  if (isTauri()) {
    const savedPath = await downloadNativeFile(filename, blob);
    return `Saved to ${savedPath}`;
  }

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
