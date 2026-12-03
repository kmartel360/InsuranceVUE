/**
 * Single platform adapter for InsureManager's unified Tauri v2 shell
 * (Windows desktop + Android mobile) with clean web browser fallbacks.
 *
 * Keep all Tauri IPC / runtime checks confined to this module so dialogs,
 * pages, and stores stay platform-agnostic.
 */

export interface PlatformInfo {
  os: string;
  currentVersion: string;
  isDesktop: boolean;
  isMobile: boolean;
  supportsOutlookCom: boolean;
  supportsUpdater: boolean;
}

export interface AppUpdateCheckResult {
  available: boolean;
  currentVersion: string;
  latestVersion: string | null;
  notes: string | null;
  platform: string;
}

export interface OutlookComposeOptions {
  to: string;
  subject: string;
  body: string;
  /** Original filename — used for the temp attachment name on Windows. */
  fileName: string;
  /** Base64-encoded bytes of the attachment. */
  fileData: string;
}

export interface NativeDragEnterPayload {
  filenames: string[];
  x: number;
  y: number;
}

export interface NativeDroppedFileMeta {
  id: string;
  fileName: string;
  size: number;
}

export interface NativeFileDropPayload {
  files: NativeDroppedFileMeta[];
  x: number;
  y: number;
}

export interface NativeFileDragHandlers {
  onDragEnter?: (payload: NativeDragEnterPayload) => void;
  onDragLeave?: () => void;
  onFileDrop?: (payload: NativeFileDropPayload) => void;
}

interface TauriGlobal {
  core: {
    invoke: <T = unknown>(cmd: string, args?: Record<string, unknown>) => Promise<T>;
  };
  event?: {
    listen: <T = unknown>(
      event: string,
      handler: (event: { payload: T }) => void,
    ) => Promise<() => void>;
  };
}

function getTauriGlobal(): TauriGlobal | null {
  if (typeof window === "undefined") return null;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const candidate = (window as any).__TAURI__ as TauriGlobal | undefined;
  return candidate?.core?.invoke ? candidate : null;
}

function isAndroidUserAgent(): boolean {
  return typeof navigator !== "undefined" && /android/i.test(navigator.userAgent);
}

/** True when running inside the InsureManager Tauri v2 shell (Windows or Android). */
export function isTauri(): boolean {
  return typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
}

/** True when running inside the Tauri v2 desktop shell (Windows/macOS/Linux). */
export function isDesktopShell(): boolean {
  return isTauri() && !isAndroidUserAgent();
}

/** True when running inside the Tauri v2 Android shell. */
export function isAndroidShell(): boolean {
  return isTauri() && isAndroidUserAgent();
}

/**
 * True when running on the desktop Tauri shell where Classic Outlook COM
 * automation and 1-click `.eml` launch are available.
 */
export function canOpenOutlookClassic(): boolean {
  return isDesktopShell();
}

let cachedPlatformInfo: PlatformInfo | null = null;

/** Query authoritative platform metadata from the Tauri Rust backend (cached). */
export async function getPlatformInfo(): Promise<PlatformInfo> {
  if (cachedPlatformInfo) return cachedPlatformInfo;
  const tauri = getTauriGlobal();
  if (!isTauri() || !tauri) {
    return {
      os: "web",
      currentVersion: "",
      isDesktop: false,
      isMobile: false,
      supportsOutlookCom: false,
      supportsUpdater: false,
    };
  }
  cachedPlatformInfo = await tauri.core.invoke<PlatformInfo>("get_platform_info");
  return cachedPlatformInfo;
}

/** Reset cached platform metadata (for unit tests). */
export function resetPlatformInfoCache(): void {
  cachedPlatformInfo = null;
}

/** Convert a Blob to a Base64 string (without the data-URL prefix). */
export function blobToBase64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = typeof reader.result === "string" ? reader.result : "";
      const idx = result.indexOf(",");
      resolve(idx >= 0 ? result.slice(idx + 1) : result);
    };
    reader.onerror = () => reject(reader.error ?? new Error("Failed to read file blob"));
    reader.readAsDataURL(blob);
  });
}

/**
 * Open a file blob in the OS default viewer via the Tauri shell:
 * - Windows: writes to temp dir and opens with `tauri-plugin-opener` (PDF viewer, Classic Outlook for `.eml`).
 * - Android: writes to `Downloads/InsureManager/` via MediaStore and opens the Android viewer chooser.
 */
export async function openNativeFile(fileName: string, blob: Blob): Promise<void> {
  const tauri = getTauriGlobal();
  if (!tauri) {
    throw new Error("Tauri native bridge is not available.");
  }
  const fileData = await blobToBase64(blob);
  await tauri.core.invoke("open_file", { fileName, fileData });
}

/**
 * Save a file blob to the device's Downloads directory via the Tauri shell.
 * Returns a human-readable destination path.
 */
export async function downloadNativeFile(fileName: string, blob: Blob): Promise<string> {
  const tauri = getTauriGlobal();
  if (!tauri) {
    throw new Error("Tauri native bridge is not available.");
  }
  const fileData = await blobToBase64(blob);
  return tauri.core.invoke<string>("download_file", { fileName, fileData });
}

/**
 * Open Outlook Classic on Windows with a pre-populated compose window and attached file.
 * Resolves with the temp-file path on success; rejects with an error message containing
 * the saved file path if Outlook Classic is unavailable.
 */
export async function openOutlookCompose(options: OutlookComposeOptions): Promise<string> {
  const tauri = getTauriGlobal();
  if (!tauri) {
    throw new Error("Tauri native bridge is not available.");
  }
  return tauri.core.invoke<string>("open_email_compose", {
    to: options.to,
    subject: options.subject,
    body: options.body,
    fileName: options.fileName,
    fileData: options.fileData,
  });
}

/**
 * Open an external URL or protocol handler (such as `mailto:`) via `tauri-plugin-opener`.
 */
export async function openExternalUrl(url: string): Promise<void> {
  const tauri = getTauriGlobal();
  if (!tauri) {
    window.location.href = url;
    return;
  }
  await tauri.core.invoke("plugin:opener|open_url", { url, withHint: null });
}

/**
 * Check GitHub Releases for a newer Windows or Android app build.
 * Returns `null` when running in a standard browser outside the Tauri shell.
 */
export async function checkForAppUpdate(): Promise<AppUpdateCheckResult | null> {
  const tauri = getTauriGlobal();
  if (!isTauri() || !tauri) return null;
  return tauri.core.invoke<AppUpdateCheckResult>("check_for_app_update");
}

/**
 * Download, verify, and install the latest Windows or Android update from GitHub Releases.
 * - Windows: verifies minisign signature, installs, and restarts automatically.
 * - Android: verifies SHA-256 checksum, saves to Downloads/InsureManager/, and opens Package Installer.
 */
export async function installAppUpdate(): Promise<string> {
  const tauri = getTauriGlobal();
  if (!tauri) {
    throw new Error("Tauri native bridge is not available.");
  }
  return tauri.core.invoke<string>("install_app_update");
}

function guessMimeTypeFromFilename(fileName: string): string {
  const ext = fileName.trim().toLowerCase().split(".").pop() ?? "";
  switch (ext) {
    case "msg":
      return "application/vnd.ms-outlook";
    case "eml":
      return "message/rfc822";
    case "pdf":
      return "application/pdf";
    case "png":
      return "image/png";
    case "jpg":
    case "jpeg":
      return "image/jpeg";
    case "webp":
      return "image/webp";
    case "docx":
      return "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
    case "doc":
      return "application/msword";
    case "xlsx":
      return "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";
    case "csv":
      return "text/csv";
    case "txt":
      return "text/plain";
    default:
      return "application/octet-stream";
  }
}

/**
 * Claim the raw bytes of a file staged by the native Windows OLE drop target
 * (e.g. an email or attachment dragged directly out of Classic Outlook) and
 * wrap them in a standard browser `File` object.
 */
export async function claimNativeDroppedFile(id: string, fileName: string): Promise<File> {
  const tauri = getTauriGlobal();
  if (!tauri) {
    throw new Error("Tauri native bridge is not available.");
  }
  const raw = await tauri.core.invoke<ArrayBuffer | Uint8Array | number[]>("take_dropped_file", {
    id,
  });
  const bytes =
    raw instanceof ArrayBuffer ? new Uint8Array(raw) : new Uint8Array(raw);
  return new File([bytes], fileName, { type: guessMimeTypeFromFilename(fileName) });
}

/**
 * Subscribe to native Windows OLE virtual-file drag-and-drop events emitted
 * by the Tauri shell (e.g. emails or attachments dragged directly from Classic
 * Outlook). Returns an async cleanup function; no-ops in standard browsers.
 */
export async function listenNativeFileDrag(
  handlers: NativeFileDragHandlers,
): Promise<() => void> {
  const tauri = getTauriGlobal();
  if (!isTauri() || !tauri?.event?.listen) {
    return () => {};
  }

  const unlisteners: Array<() => void> = [];
  try {
    if (handlers.onDragEnter) {
      const cb = handlers.onDragEnter;
      unlisteners.push(
        await tauri.event.listen<NativeDragEnterPayload>("insure://native-drag-enter", (ev) => {
          cb(ev.payload);
        }),
      );
    }
    if (handlers.onDragLeave) {
      const cb = handlers.onDragLeave;
      unlisteners.push(
        await tauri.event.listen<void>("insure://native-drag-leave", () => {
          cb();
        }),
      );
    }
    if (handlers.onFileDrop) {
      const cb = handlers.onFileDrop;
      unlisteners.push(
        await tauri.event.listen<NativeFileDropPayload>("insure://native-file-drop", (ev) => {
          cb(ev.payload);
        }),
      );
    }
  } catch {
    for (const unlisten of unlisteners) {
      unlisten();
    }
    return () => {};
  }

  return () => {
    for (const unlisten of unlisteners) {
      try {
        unlisten();
      } catch {
        // ignore listener teardown errors
      }
    }
  };
}
