import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import {
  canOpenOutlookClassic,
  checkForAppUpdate,
  claimNativeDroppedFile,
  downloadNativeFile,
  getPlatformInfo,
  installAppUpdate,
  isAndroidShell,
  isDesktopShell,
  isTauri,
  listenNativeFileDrag,
  openExternalUrl,
  openNativeFile,
  openOutlookCompose,
  resetPlatformInfoCache,
} from "./platform";

const originalUserAgent = navigator.userAgent;

function setUserAgent(ua: string) {
  Object.defineProperty(navigator, "userAgent", {
    value: ua,
    configurable: true,
  });
}

function setTauriBridge(
  invoke?: ReturnType<typeof vi.fn>,
  listen?: ReturnType<typeof vi.fn>,
) {
  if (invoke) {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (window as any).__TAURI_INTERNALS__ = {};
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (window as any).__TAURI__ = {
      core: { invoke },
      ...(listen ? { event: { listen } } : {}),
    };
  } else {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    delete (window as any).__TAURI_INTERNALS__;
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    delete (window as any).__TAURI__;
  }
}

describe("platform adapter", () => {
  beforeEach(() => {
    resetPlatformInfoCache();
    setTauriBridge(undefined);
    setUserAgent(originalUserAgent);
  });

  afterEach(() => {
    resetPlatformInfoCache();
    setTauriBridge(undefined);
    setUserAgent(originalUserAgent);
  });

  it("reports plain browser when Tauri globals are absent", async () => {
    expect(isTauri()).toBe(false);
    expect(isDesktopShell()).toBe(false);
    expect(isAndroidShell()).toBe(false);
    expect(canOpenOutlookClassic()).toBe(false);
    await expect(getPlatformInfo()).resolves.toEqual({
      os: "web",
      currentVersion: "",
      isDesktop: false,
      isMobile: false,
      supportsOutlookCom: false,
      supportsUpdater: false,
    });
    await expect(checkForAppUpdate()).resolves.toBeNull();
  });

  it("identifies Windows desktop shell and enables Outlook Classic + file bridges", async () => {
    const invoke = vi.fn().mockResolvedValue("C:\\Users\\Broker\\Downloads\\quote.pdf");
    setTauriBridge(invoke);
    setUserAgent("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Edg/131.0");

    expect(isTauri()).toBe(true);
    expect(isDesktopShell()).toBe(true);
    expect(isAndroidShell()).toBe(false);
    expect(canOpenOutlookClassic()).toBe(true);

    const blob = new Blob(["PDF"], { type: "application/pdf" });
    await openNativeFile("quote.pdf", blob);
    expect(invoke).toHaveBeenCalledWith("open_file", {
      fileName: "quote.pdf",
      fileData: expect.any(String),
    });

    const saved = await downloadNativeFile("quote.pdf", blob);
    expect(saved).toBe("C:\\Users\\Broker\\Downloads\\quote.pdf");
    expect(invoke).toHaveBeenCalledWith("download_file", {
      fileName: "quote.pdf",
      fileData: expect.any(String),
    });

    await openOutlookCompose({
      to: "client@example.com",
      subject: "Your Quote",
      body: "Attached.",
      fileName: "quote.pdf",
      fileData: "UERG",
    });
    expect(invoke).toHaveBeenCalledWith("open_email_compose", {
      to: "client@example.com",
      subject: "Your Quote",
      body: "Attached.",
      fileName: "quote.pdf",
      fileData: "UERG",
    });

    await openExternalUrl("mailto:client@example.com");
    expect(invoke).toHaveBeenCalledWith("plugin:opener|open_url", {
      url: "mailto:client@example.com",
      withHint: null,
    });
  });

  it("identifies Android shell and disables Windows Outlook Classic COM", async () => {
    const invoke = vi
      .fn()
      .mockResolvedValueOnce({
        os: "android",
        currentVersion: "2.0.0",
        isDesktop: false,
        isMobile: true,
        supportsOutlookCom: false,
        supportsUpdater: true,
      })
      .mockResolvedValueOnce({
        available: true,
        currentVersion: "2.0.0",
        latestVersion: "2.1.0",
        notes: "Release notes",
        platform: "android",
      })
      .mockResolvedValueOnce("Opening Android installer for v2.1.0.");
    setTauriBridge(invoke);
    setUserAgent("Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 Mobile Safari/537.36");

    expect(isTauri()).toBe(true);
    expect(isDesktopShell()).toBe(false);
    expect(isAndroidShell()).toBe(true);
    expect(canOpenOutlookClassic()).toBe(false);

    const info = await getPlatformInfo();
    expect(info.os).toBe("android");
    expect(info.isMobile).toBe(true);
    expect(info.supportsUpdater).toBe(true);
    expect(invoke).toHaveBeenCalledTimes(1);

    // Second call uses cached value
    await getPlatformInfo();
    expect(invoke).toHaveBeenCalledTimes(1);

    const update = await checkForAppUpdate();
    expect(update?.available).toBe(true);
    expect(update?.latestVersion).toBe("2.1.0");
    expect(invoke).toHaveBeenCalledWith("check_for_app_update");

    const installMsg = await installAppUpdate();
    expect(installMsg).toContain("v2.1.0");
    expect(invoke).toHaveBeenCalledWith("install_app_update");
  });

  it("claims staged native dropped files and wires native drag listeners", async () => {
    const rawBytes = new Uint8Array([0xd0, 0xcf, 0x11, 0xe0]).buffer;
    const invoke = vi.fn().mockResolvedValue(rawBytes);
    const registered: Record<string, (ev: { payload: unknown }) => void> = {};
    const unlistenFns: Array<ReturnType<typeof vi.fn>> = [];
    const listen = vi.fn(async (eventName: string, cb: (ev: { payload: unknown }) => void) => {
      registered[eventName] = cb;
      const fn = vi.fn();
      unlistenFns.push(fn);
      return fn;
    });
    setTauriBridge(invoke, listen);

    const file = await claimNativeDroppedFile("drop-1", "RE_ Renewal.msg");
    expect(invoke).toHaveBeenCalledWith("take_dropped_file", { id: "drop-1" });
    expect(file.name).toBe("RE_ Renewal.msg");
    expect(file.type).toBe("application/vnd.ms-outlook");
    expect(file.size).toBe(4);

    const onDragEnter = vi.fn();
    const onDragLeave = vi.fn();
    const onFileDrop = vi.fn();
    const cleanup = await listenNativeFileDrag({ onDragEnter, onDragLeave, onFileDrop });

    registered["insure://native-drag-enter"]?.({
      payload: { filenames: ["RE_ Renewal.msg"], x: 120, y: 80 },
    });
    expect(onDragEnter).toHaveBeenCalledWith({ filenames: ["RE_ Renewal.msg"], x: 120, y: 80 });

    registered["insure://native-drag-leave"]?.({ payload: undefined });
    expect(onDragLeave).toHaveBeenCalledOnce();

    registered["insure://native-file-drop"]?.({
      payload: {
        files: [{ id: "drop-1", fileName: "RE_ Renewal.msg", size: 4 }],
        x: 120,
        y: 80,
      },
    });
    expect(onFileDrop).toHaveBeenCalledOnce();

    cleanup();
    expect(unlistenFns).toHaveLength(3);
    for (const fn of unlistenFns) {
      expect(fn).toHaveBeenCalledOnce();
    }
  });
});
