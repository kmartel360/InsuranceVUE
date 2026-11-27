import { beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import GlobalSearch from "./GlobalSearch.vue";

const routerPush = vi.fn();
const apiGet = vi.fn();

vi.mock("vue-router", () => ({ useRouter: () => ({ push: routerPush }) }));
vi.mock("@/services/api", () => ({ api: { get: (...args: unknown[]) => apiGet(...args) } }));
vi.mock("@/utils/recentClients", () => ({ getRecentClients: () => [] }));
vi.mock("@vueuse/core", () => ({
  useDebounceFn: <T extends (...args: never[]) => unknown>(fn: T) => fn,
}));

const AutoCompleteStub = {
  name: "AutoComplete",
  props: ["modelValue", "suggestions", "placeholder"],
  emits: ["update:modelValue", "focus", "complete", "item-select"],
  template: `
    <div>
      <div v-for="group in suggestions" :key="group.label" data-testid="search-group">
        <slot name="optiongroup" :option="group" />
        <div v-for="item in group.items" :key="item.label" data-testid="search-item">
          <slot name="option" :option="item" />
        </div>
      </div>
      <slot name="empty" />
    </div>
  `,
};

describe("GlobalSearch", () => {
  beforeEach(() => {
    routerPush.mockReset();
    apiGet.mockReset();
  });

  it("renders and focuses safely after force-selection clears the model to null", async () => {
    const wrapper = mount(GlobalSearch, {
      global: {
        stubs: {
          AutoComplete: AutoCompleteStub,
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

  it("returns clients, members, and policies (without activities or merge controls) and navigates to member profiles", async () => {
    apiGet.mockResolvedValue({
      data: {
        clients: [
          {
            type: "client",
            customer_code: "ACME01",
            name: "Acme Holdings",
            phone: "519-555-0100",
            city: "London",
            province: "ON",
          },
        ],
        members: [
          {
            type: "member",
            id: 42,
            name: "Jane Doe",
            member_type: "insured",
            phone: "519-555-0199",
            email: "jane@example.com",
            account_names: ["Acme Holdings"],
          },
        ],
        policies: [
          {
            type: "policy",
            id: 7,
            policy_number: "POL-1001",
            customer_code: "ACME01",
            client_name: "Acme Holdings",
            line_of_business: "Auto",
            insurance_company: "Intact",
            is_active: true,
          },
        ],
      },
    });

    const wrapper = mount(GlobalSearch, {
      global: {
        stubs: {
          AutoComplete: AutoCompleteStub,
          Tag: { props: ["value"], template: "<span>{{ value }}</span>" },
        },
      },
    });

    try {
      const autocomplete = wrapper.findComponent({ name: "AutoComplete" });
      expect(autocomplete.props("placeholder")).toBe("Search clients, members, policies…");

      autocomplete.vm.$emit("complete", { query: "Jane" });
      await flushPromises();

      expect(apiGet).toHaveBeenCalledWith("/search", { params: { q: "Jane" } });
      const text = wrapper.text();
      expect(text).toContain("Clients");
      expect(text).toContain("Members");
      expect(text).toContain("Policies");
      expect(text).toContain("Jane Doe");
      expect(text).toContain("Acme Holdings");
      expect(text).not.toContain("Activities");
      expect(text).not.toContain("Merge");

      const groups = autocomplete.props("suggestions") as Array<{
        label: string;
        items: Array<{ _type: string; id?: number }>;
      }>;
      const memberItem = groups.find((g) => g.label === "Members")!.items[0]!;
      autocomplete.vm.$emit("item-select", { value: memberItem });
      await flushPromises();

      expect(routerPush).toHaveBeenCalledWith("/members/42");
    } finally {
      wrapper.unmount();
    }
  });

  it("renders a search-typed input with password-manager autofill suppression attributes", () => {
    const wrapper = mount(GlobalSearch, {
      global: {
        plugins: [PrimeVue],
      },
    });
    try {
      expect(wrapper.find('[role="search"]').exists()).toBe(true);
      const input = wrapper.find("input");
      expect(input.exists()).toBe(true);
      expect(input.attributes("type")).toBe("search");
      expect(input.attributes("name")).toBe("global-workspace-search");
      expect(input.attributes("autocomplete")).toBe("off");
      expect(input.attributes("data-1p-ignore")).toBe("true");
      expect(input.attributes("data-lpignore")).toBe("true");
      expect(input.attributes("data-bwignore")).toBe("true");
      expect(input.attributes("data-protonpass-ignore")).toBe("true");
      expect(input.attributes("data-form-type")).toBe("other");
    } finally {
      wrapper.unmount();
    }
  });
});
