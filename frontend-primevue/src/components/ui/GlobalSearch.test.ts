import { describe, expect, it, vi } from "vite-plus/test";
import { mount } from "@vue/test-utils";
import GlobalSearch from "./GlobalSearch.vue";

vi.mock("vue-router", () => ({ useRouter: () => ({ push: vi.fn() }) }));
vi.mock("@/services/api", () => ({ api: { get: vi.fn() } }));
vi.mock("@/utils/recentClients", () => ({ getRecentClients: () => [] }));

describe("GlobalSearch", () => {
  it("renders and focuses safely after force-selection clears the model to null", async () => {
    const wrapper = mount(GlobalSearch, {
      global: {
        stubs: {
          AutoComplete: {
            name: "AutoComplete",
            props: ["modelValue"],
            emits: ["update:modelValue", "focus"],
            template: "<div><slot name='empty' /></div>",
          },
        },
      },
    });
    try {
      const autocomplete = wrapper.findComponent({ name: "AutoComplete" });
      autocomplete.vm.$emit("update:modelValue", null);
      await wrapper.vm.$nextTick();
      autocomplete.vm.$emit("focus");
      await wrapper.vm.$nextTick();
      expect(wrapper.text()).toContain("Type to search");
    } finally {
      wrapper.unmount();
    }
  });
});