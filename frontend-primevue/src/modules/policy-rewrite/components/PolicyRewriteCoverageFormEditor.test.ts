import { expect, it, vi } from "vite-plus/test";
import { flushPromises, mount } from "@vue/test-utils";
import { reactive } from "vue";
import PrimeVue from "primevue/config";
import InputText from "primevue/inputtext";
import type {
  PolicyRewriteFormContract,
  PolicyRewriteFormDefinition,
} from "@/services/policyRewriteApi";
import type { SourceContext } from "@/modules/coverage-builder-rewrite/services/coverageBuilderApi";
import PolicyRewriteCoverageFormEditor from "./PolicyRewriteCoverageFormEditor.vue";

const form: PolicyRewriteFormDefinition = {
  id: 31,
  version: 2,
  name: "Commercial Property",
  description: "",
  pages: [],
  specialty_pages: [],
};
const sourceContext: SourceContext = {
  account: {
    customer_code: "123456",
    name: "Current account",
    phone: null,
    email: null,
    address: {
      address1: null,
      address2: null,
      city: null,
      province: null,
      postal_code: null,
    },
  },
  members: [],
  primary_insured_id: null,
};

function contract(): PolicyRewriteFormContract {
  return {
    schema_version: 1,
    form_id: 31,
    form_version: 2,
    policy_answers: {},
    policy_specialty_pages: [],
    locations: [
      {
        location_id: "location-one",
        address: {
          address1: "18 Main Street",
          address2: null,
          city: "Ottawa",
          province: "ON",
          postal_code: "K1A 0A1",
        },
        answers: {},
        specialty_pages: [],
      },
    ],
  };
}

it("updates one reactive location without mutating its saved baseline", async () => {
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  const saved = reactive(contract());
  const wrapper = mount(PolicyRewriteCoverageFormEditor, {
    props: { form, modelValue: saved, sourceContext },
    global: { plugins: [PrimeVue] },
  });

  await wrapper.findAllComponents(InputText)[0]!.vm.$emit("update:modelValue", "22 King Street");
  await flushPromises();

  const emitted = wrapper.emitted("update:modelValue")?.at(-1)?.[0] as
    | PolicyRewriteFormContract
    | undefined;
  expect(emitted?.locations[0]?.address.address1).toBe("22 King Street");
  expect(saved.locations[0]?.address.address1).toBe("18 Main Street");
  wrapper.unmount();
  vi.unstubAllGlobals();
});
