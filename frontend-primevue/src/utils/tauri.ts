/**
 * Tauri integration utilities.
 *
 * The app can run either as a Tauri desktop window or in a plain browser.
 * `isTauri()` detects which context we're in, and `openEmailCompose` invokes
 * the native Rust command that opens Outlook with a pre-attached file.
 *
 * Tauri 2 injects `__TAURI_INTERNALS__` into the webview regardless of the
 * `withGlobalTauri` setting, so it is the most reliable detection signal.
 * With `withGlobalTauri: true` the full API surface is also available at
 * `window.__TAURI__`.
 */

export function isTauri(): boolean {
  return typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
}

export interface EmailComposeOptions {
  to: string;
  subject: string;
  body: string;
  /** Original filename — used for the temp-file name. */
  fileName: string;
  /** Base64-encoded bytes of the attachment. */
  fileData: string;
}

/**
 * Invoke the native `open_email_compose` Tauri command.
 *
 * Resolves with the absolute temp-file path on success.
 * Rejects with an error string (which also contains the temp path) when
 * Outlook is unavailable.
 */
export async function openEmailCompose(options: EmailComposeOptions): Promise<string> {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tauri = (window as any).__TAURI__ as {
    core: { invoke: (cmd: string, args: Record<string, unknown>) => Promise<unknown> };
  };
  return tauri.core.invoke("open_email_compose", {
    to: options.to,
    subject: options.subject,
    body: options.body,
    fileName: options.fileName,
    fileData: options.fileData,
  }) as Promise<string>;
}

/**
 * Open a file blob with the OS default application (Tauri only).
 * Downloads the blob, writes it to a temp file, and hands it to the OS.
 */
export async function openFile(fileName: string, blob: Blob): Promise<void> {
  const fileData = await blobToBase64(blob);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tauri = (window as any).__TAURI__ as {
    core: { invoke: (cmd: string, args: Record<string, unknown>) => Promise<unknown> };
  };
  await tauri.core.invoke("open_file", { fileName, fileData });
}

/**
 * Open the OS default email client with a pre-filled compose window.
 *
 * In Tauri uses `tauri-plugin-opener` to open the mailto: URL so Outlook (or
 * whatever is set as default) receives it. In the browser falls back to
 * `window.location.href` which triggers the same OS handler.
 *
 * No attachment — use `openEmailCompose` when a file attachment is needed.
 */
export async function openMailto(to: string, subject: string, body: string): Promise<void> {
  const url =
    `mailto:${encodeURIComponent(to)}` +
    `?subject=${encodeURIComponent(subject)}` +
    `&body=${encodeURIComponent(body)}`;

  if (isTauri()) {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const tauri = (window as any).__TAURI__ as {
      core: { invoke: (cmd: string, args: Record<string, unknown>) => Promise<unknown> };
    };
    // tauri-plugin-opener exposes open_url for external protocol URLs
    await tauri.core.invoke("plugin:opener|open_url", { url, withHint: null });
  } else {
    window.location.href = url;
  }
}

/** Convert a Blob to a Base64 string (without the data-URL prefix). */
export function blobToBase64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve((reader.result as string).split(",")[1]!);
    reader.onerror = reject;
    reader.readAsDataURL(blob);
  });
}
