import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import InputText from "primevue/inputtext";
import Checkbox from "primevue/checkbox";
import Select from "primevue/select";
import { defaultCommercialContract } from "@/services/policyRewriteApi";
import Customer from "./RewriteCommercialCustomerInformation.vue";
import Declaration from "./RewriteCommercialBrokerDeclaration.vue";
import Address from "./RewriteCommercialAddressFields.vue";

let wrapper: VueWrapper;
beforeEach(() => {
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener() {},
    removeEventListener() {},
  }));
});
afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});

it("keeps credit details when consent visibility changes and does not create independent customer names", async () => {
  const contract = defaultCommercialContract();
  contract.credit_consent.first_name = "Recorded";
  contract.credit_consent.phone = "613-555-0101";
  contract.credit_consent.home_address.address1 = "20 Home Street";
  wrapper = mount(Customer, {
    props: { modelValue: contract, namedInsuredNames: ["Example Ltd.", "Second Insured"] },
    global: { plugins: [PrimeVue] },
  });
  expect(wrapper.find("#commercial-consent-first_name").exists()).toBe(false);
  expect(wrapper.find("#commercial-consent-phone").exists()).toBe(false);
  expect(wrapper.find(".customer-credit-consent").findAll("input")).toHaveLength(1);
  expect(wrapper.findAllComponents(Address)).toHaveLength(1);
  expect(wrapper.findAll("input[readonly]").length).toBe(7);
  wrapper.findComponent(Checkbox).vm.$emit("update:modelValue", true);
  const result = wrapper.emitted("update:modelValue")?.[0]?.[0];
  expect(result).toMatchObject({
    credit_consent: {
      received: true,
      first_name: "Recorded",
      phone: "613-555-0101",
      home_address: { address1: "20 Home Street" },
    },
  });
  await wrapper.setProps({ modelValue: result });
  expect(wrapper.find<HTMLInputElement>("#commercial-consent-first_name").element.value).toBe(
    "Recorded",
  );
  expect(wrapper.find<HTMLInputElement>("#commercial-consent-phone").element.value).toBe(
    "613-555-0101",
  );
  expect(wrapper.findAllComponents(Address)).toHaveLength(2);
  wrapper.findComponent(Checkbox).vm.$emit("update:modelValue", false);
  const hidden = wrapper.emitted("update:modelValue")?.[1]?.[0];
  expect(hidden).toMatchObject({
    credit_consent: {
      received: false,
      first_name: "Recorded",
      phone: "613-555-0101",
      home_address: { address1: "20 Home Street" },
    },
  });
  await wrapper.setProps({ modelValue: hidden });
  expect(wrapper.find(".customer-credit-consent").findAll("input")).toHaveLength(1);
  expect(wrapper.findAllComponents(Address)).toHaveLength(1);
});

it("guards read-only customer and declaration controls against answer updates", () => {
  const contract = defaultCommercialContract();
  contract.credit_consent.received = true;
  wrapper = mount(Customer, {
    props: { modelValue: contract, namedInsuredNames: ["Insured"], readonly: true },
    global: { plugins: [PrimeVue] },
  });
  wrapper.findComponent(Checkbox).vm.$emit("update:modelValue", true);
  wrapper
    .findAllComponents(InputText)
    .find((input) => input.attributes("id") === "commercial-consent-phone")!
    .vm.$emit("update:modelValue", "changed");
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
  wrapper.unmount();
  wrapper = mount(Declaration, {
    props: { modelValue: contract.broker_declaration, readonly: true },
    global: { plugins: [PrimeVue] },
  });

  wrapper.findComponent(Select).vm.$emit("update:modelValue", true);
  wrapper
    .findAllComponents(InputText)
    .find((input) => input.attributes("id") === "commercial-applicant-since")!
    .vm.$emit("update:modelValue", "2020-03");
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
});

it("hides all credit detail fields on read-only views when consent is not checked", () => {
  wrapper = mount(Customer, {
    props: { modelValue: defaultCommercialContract(), namedInsuredNames: [], readonly: true },
    global: { plugins: [PrimeVue] },
  });
  expect(wrapper.find(".customer-credit-consent").findAll("input")).toHaveLength(1);
  expect(wrapper.findAllComponents(Address)).toHaveLength(1);
  expect(wrapper.find<HTMLInputElement>("#commercial-credit-consent").element.disabled).toBe(true);
});

it("records credit consent prior address and broker recommendation", () => {
  const contract = defaultCommercialContract();
  contract.credit_consent.received = true;
  wrapper = mount(Customer, {
    props: { modelValue: contract, namedInsuredNames: ["Insured"] },
    global: { plugins: [PrimeVue] },
  });
  wrapper
    .findAllComponents(InputText)
    .find((input) => input.attributes("id") === "commercial-consent-prior-address")!
    .vm.$emit("update:modelValue", "99 Old Rd, Ottawa, ON");
  expect(wrapper.emitted("update:modelValue")?.[0]?.[0]).toMatchObject({
    credit_consent: { prior_address: "99 Old Rd, Ottawa, ON" },
  });

  wrapper.unmount();
  wrapper = mount(Declaration, {
    props: { modelValue: contract.broker_declaration },
    global: { plugins: [PrimeVue] },
  });
  wrapper
    .findAllComponents(Select)
    .find((select) => select.props("inputId") === "commercial-recommend-risk")!
    .vm.$emit("update:modelValue", true);
  expect(wrapper.emitted("update:modelValue")?.[0]?.[0]).toMatchObject({
    recommend_risk: true,
  });
});
