import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import GoogleReauthDialog from "./GoogleReauthDialog.vue";
import { googleReauthVisible } from "@/utils/googleReauth";

const mocks = vi.hoisted(() => ({ push: vi.fn(), getAuthUrl: vi.fn() }));
vi.mock("vue-router", () => ({ useRouter: () => ({ push: mocks.push }) }));
vi.mock("@/services/googleCalendarApi", () => ({
  googleCalendarApi: { getAuthUrl: mocks.getAuthUrl },
}));

let wrapper: VueWrapper;

beforeEach(async () => {
  vi.clearAllMocks();
  googleReauthVisible.value = true;
  wrapper = mount(GoogleReauthDialog, {
    attachTo: document.body,
    global: { plugins: [PrimeVue] },
  });
  await flushPromises();
});

afterEach(() => {
  wrapper.unmount();
  googleReauthVisible.value = false;
  vi.restoreAllMocks();
});

function button(label: string) {
  return wrapper.findAllComponents(Button).find((component) => component.props("label") === label)!;
}

describe("Google reconnect dialog", () => {
  it("explains the connection problem without showing server internals", () => {
    const dialog = document.querySelector('[role="dialog"]')!;
    expect(dialog.textContent).toContain("Reconnect your Google account");
    expect(dialog.textContent).toContain("still signed in to InsureManager");
    expect(dialog.textContent).not.toContain("invalid_grant");
  });

  it("opens the Integrations tab directly", async () => {
    await button("Open Integrations").trigger("click");
    await flushPromises();
    expect(mocks.push).toHaveBeenCalledWith({
      path: "/account-settings",
      query: { tab: "integrations" },
    });
    expect(googleReauthVisible.value).toBe(false);
  });

  it("can be dismissed without navigating or signing out", async () => {
    await button("Not now").trigger("click");
    expect(googleReauthVisible.value).toBe(false);
    expect(mocks.push).not.toHaveBeenCalled();
    expect(mocks.getAuthUrl).not.toHaveBeenCalled();
  });

  it("starts OAuth and leaves an actionable error if it cannot open sign-in", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    mocks.getAuthUrl.mockRejectedValueOnce(new Error("Network Error"));
    await button("Reconnect Google").trigger("click");
    await flushPromises();
    expect(mocks.getAuthUrl).toHaveBeenCalledOnce();
    expect(document.body.textContent).toContain("Could not open Google sign-in.");
    expect(button("Reconnect Google").props("loading")).toBe(false);
    expect(googleReauthVisible.value).toBe(true);
  });
});
