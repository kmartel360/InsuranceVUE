import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Select from "primevue/select";
import NewPolicyDialog from "./NewPolicyDialog.vue";
import type { Client } from "@/services/clientsApi";

const mocks = vi.hoisted(() => ({ getLinesOfBusiness: vi.fn() }));
vi.mock("@/services/commissionsApi", () => ({
  commissionsApi: { getLinesOfBusiness: mocks.getLinesOfBusiness },
}));

const client = { customer_code: "ABC123", name: "Sample Account" } as Client;

class ResizeObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}

describe("NewPolicyDialog", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.stubGlobal("ResizeObserver", ResizeObserverStub);
    vi.stubGlobal("matchMedia", () => ({
      matches: false,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }));
    mocks.getLinesOfBusiness.mockResolvedValue([
      { id: 8, name: "Personal Auto", is_active: true },
      { id: 9, name: "Homeowners", is_active: true },
    ]);
  });
  afterEach(() => vi.unstubAllGlobals());

  it("asks only for a line of business and hands it off without creating a quote", async () => {
    const wrapper = mount(NewPolicyDialog, {
      props: { modelValue: true, client },
      global: {
        plugins: [PrimeVue],
        stubs: {
          Dialog: {
            props: ["visible"],
            emits: ["update:visible"],
            template: "<div v-if='visible'><slot /><slot name='footer' /></div>",
          },
        },
      },
    });
    await flushPromises();

    expect(mocks.getLinesOfBusiness).toHaveBeenCalledOnce();
    expect(wrapper.text()).toContain("For Sample Account");
    expect(wrapper.text()).not.toContain("Insurance Company");
    expect(wrapper.text()).not.toContain("Policy Number");

    wrapper.findComponent(Select).vm.$emit("update:modelValue", 9);
    await flushPromises();
    const continueButton = wrapper.findAllComponents(Button).find((button) => button.props("label") === "Continue")!;
    await continueButton.trigger("click");

    expect(wrapper.emitted("select-lob")).toEqual([[9]]);
    expect(wrapper.emitted("success")).toBeUndefined();
  });
});