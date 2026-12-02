import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import AppUpdateBanner from "./AppUpdateBanner.vue";

const mocks = vi.hoisted(() => ({
  isTauri: vi.fn(() => false),
  checkForAppUpdate: vi.fn(),
  installAppUpdate: vi.fn(),
  toastAdd: vi.fn(),
}));

vi.mock("@/utils/platform", () => ({
  isTauri: mocks.isTauri,
  checkForAppUpdate: mocks.checkForAppUpdate,
  installAppUpdate: mocks.installAppUpdate,
}));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toastAdd }) }));

describe("AppUpdateBanner", () => {
  beforeEach(() => {
    mocks.isTauri.mockReset().mockReturnValue(false);
    mocks.checkForAppUpdate.mockReset();
    mocks.installAppUpdate.mockReset();
    mocks.toastAdd.mockReset();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("does nothing and stays hidden in a plain browser", async () => {
    const wrapper = mount(AppUpdateBanner, { global: { plugins: [PrimeVue] } });
    try {
      await flushPromises();
      expect(mocks.checkForAppUpdate).not.toHaveBeenCalled();
      expect(wrapper.find("[data-testid='app-update-banner']").exists()).toBe(false);
    } finally {
      wrapper.unmount();
    }
  });

  it("shows update banner inside Tauri shell and triggers install_app_update", async () => {
    mocks.isTauri.mockReturnValue(true);
    mocks.checkForAppUpdate.mockResolvedValue({
      available: true,
      currentVersion: "2.0.0",
      latestVersion: "2.1.0",
      notes: "Bug fixes",
      platform: "android",
    });
    mocks.installAppUpdate.mockResolvedValue("Opening Android installer for v2.1.0.");

    const wrapper = mount(AppUpdateBanner, { global: { plugins: [PrimeVue] } });
    try {
      await flushPromises();
      const banner = wrapper.find("[data-testid='app-update-banner']");
      expect(banner.exists()).toBe(true);
      expect(banner.text()).toContain("InsureManager v2.1.0");
      expect(banner.text()).toContain("currently v2.0.0");

      await wrapper.find("[data-testid='app-update-install-btn']").trigger("click");
      await flushPromises();

      expect(mocks.installAppUpdate).toHaveBeenCalledOnce();
      expect(mocks.toastAdd).toHaveBeenCalledWith(
        expect.objectContaining({
          severity: "info",
          summary: "Updating InsureManager",
          detail: "Opening Android installer for v2.1.0.",
        }),
      );
    } finally {
      wrapper.unmount();
    }
  });

  it("allows dismissing the banner cleanly", async () => {
    mocks.isTauri.mockReturnValue(true);
    mocks.checkForAppUpdate.mockResolvedValue({
      available: true,
      currentVersion: "2.0.0",
      latestVersion: "2.1.0",
      notes: null,
      platform: "windows",
    });

    const wrapper = mount(AppUpdateBanner, { global: { plugins: [PrimeVue] } });
    try {
      await flushPromises();
      expect(wrapper.find("[data-testid='app-update-banner']").exists()).toBe(true);
      await wrapper.find("[data-testid='app-update-dismiss-btn']").trigger("click");
      expect(wrapper.find("[data-testid='app-update-banner']").exists()).toBe(false);
    } finally {
      wrapper.unmount();
    }
  });
});
