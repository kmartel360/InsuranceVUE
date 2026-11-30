import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import RadioButton from "primevue/radiobutton";
import Button from "primevue/button";
import Textarea from "primevue/textarea";
import {
  defaultCommercialContract,
  type RewriteCommercialContract,
} from "@/services/policyRewriteApi";
import Customer from "./RewriteCommercialCustomerInformation.vue";
import Repeater from "./RewriteCommercialCustomerRepeater.vue";
import YesNo from "./RewriteCommercialYesNo.vue";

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
function render(contract = defaultCommercialContract(), readonly = false) {
  wrapper = mount(Customer, {
    props: { modelValue: contract, namedInsuredNames: ["Example Ltd."], readonly },
    global: { plugins: [PrimeVue] },
  });
}
async function apply() {
  const updates = wrapper.emitted<[RewriteCommercialContract]>("update:modelValue")!;
  const result = updates[updates.length - 1]![0];
  await wrapper.setProps({ modelValue: result });
  return result;
}

it("edits older contracts, preserves No distinctly and retains conditional explanations", async () => {
  const old = defaultCommercialContract();
  delete old.customer_information;
  render(old);
  wrapper.findAllComponents(YesNo)[0]!.vm.$emit("update:modelValue", false);
  let contract = await apply();
  expect(contract.customer_information?.website.reviewed).toBe(false);
  expect(contract.customer_information?.experience.operated_under_different_name).toBeNull();
  const details = contract.customer_information!;
  details.experience.operated_under_different_name = true;
  details.experience.different_name_details = "Previously Example Services";
  details.insurance_history.cancelled_declined_or_refused = true;
  details.insurance_history.explanation = "Prior history explanation";
  details.current_policies.other_explanation = true;
  details.current_policies.other_explanation_details = "Prior coverage explanation";
  await wrapper.setProps({ modelValue: { ...contract } });
  expect(wrapper.findAll("textarea")).toHaveLength(5);
  wrapper.findAllComponents(YesNo)[1]!.vm.$emit("update:modelValue", false);
  contract = await apply();
  expect(contract.customer_information?.experience.different_name_details).toBe(
    "Previously Example Services",
  );
  expect(wrapper.findAll("textarea")).toHaveLength(4);
  wrapper.findAllComponents(YesNo)[2]!.vm.$emit("update:modelValue", false);
  contract = await apply();
  expect(contract.customer_information?.insurance_history.explanation).toBe(
    "Prior history explanation",
  );
  wrapper
    .findAllComponents(Button)
    .find((button) => button.attributes("aria-label") === "Clear current insurance situation")!
    .vm.$emit("click");
  contract = await apply();
  expect(contract.customer_information?.current_policies.other_explanation_details).toBe(
    "Prior coverage explanation",
  );
  expect(wrapper.findAll("textarea")).toHaveLength(2);
});

it("adds, edits and removes independent policy rows and keeps them available with status flags", async () => {
  render();
  wrapper.findAllComponents(Repeater)[0]!.vm.$emit("add");
  let contract = await apply();
  const firstId = contract.customer_information!.current_policies.rows[0]!.id;
  wrapper.findAllComponents(Repeater)[0]!.vm.$emit("add");
  contract = await apply();
  const secondId = contract.customer_information!.current_policies.rows[1]!.id;
  expect(firstId).not.toBe(secondId);
  wrapper
    .findAllComponents(InputText)
    .find((input) => input.attributes("aria-label") === "Current policy 2 Broker")!
    .vm.$emit("update:modelValue", "External Broker");
  contract = await apply();
  expect(contract.customer_information!.current_policies.rows[0]!.broker).toBeNull();
  expect(contract.customer_information!.current_policies.rows[1]!.broker).toBe("External Broker");
  wrapper
    .findAllComponents(RadioButton)
    .find((radio) => (radio.props() as { value?: string }).value === "new_venture")!
    .vm.$emit("update:modelValue", "new_venture");
  contract = await apply();
  expect(contract.customer_information!.current_policies.new_venture).toBe(true);
  expect(wrapper.findAllComponents(Repeater)[0]!.findAll('[role="row"]')).toHaveLength(3);
  wrapper.findAllComponents(Repeater)[0]!.vm.$emit("remove", firstId);
  contract = await apply();
  expect(contract.customer_information!.current_policies.rows.map((row) => row.id)).toEqual([
    secondId,
  ]);
  wrapper.findAllComponents(Repeater)[1]!.vm.$emit("add");
  contract = await apply();
  expect(contract.customer_information!.other_policies.rows).toHaveLength(1);
  expect(contract.customer_information!.current_policies.rows[0]!.broker).toBe("External Broker");
});

it("shows reserve only for open claims while retaining it when closed", async () => {
  render();
  wrapper.findAllComponents(Repeater)[2]!.vm.$emit("add");
  let contract = await apply();
  const claimId = contract.customer_information!.claims.rows[0]!.id;
  expect(wrapper.find('[aria-label="Claim 1 reserve"]').exists()).toBe(false);
  wrapper.findComponent(Select).vm.$emit("update:modelValue", "open");
  contract = await apply();
  expect(wrapper.find('input[aria-label="Claim 1 reserve"]').exists()).toBe(true);
  wrapper
    .findAllComponents(InputNumber)
    .find((input) => input.find("input").attributes("aria-label") === "Claim 1 reserve")!
    .vm.$emit("update:modelValue", 5000);
  contract = await apply();
  wrapper.findComponent(Select).vm.$emit("update:modelValue", "closed");
  contract = await apply();
  expect(contract.customer_information!.claims.rows[0]!.reserve).toBe(5000);
  expect(wrapper.find('input[aria-label="Claim 1 reserve"]').exists()).toBe(false);
  wrapper.findAllComponents(Repeater)[2]!.vm.$emit("remove", claimId);
  contract = await apply();
  expect(contract.customer_information!.claims.rows).toEqual([]);
});

it("adds loss payees to older business information and edits/removes rows by stable ID", async () => {
  const old = defaultCommercialContract();
  delete old.customer_information!.loss_payees;
  render(old);
  const repeater = () => wrapper.findAllComponents(Repeater)[3]!;
  expect(repeater().find('[role="table"]').attributes("aria-label")).toBe("Loss payees");
  repeater().vm.$emit("add");
  let contract = await apply();
  const firstId = contract.customer_information!.loss_payees!.rows[0]!.id;
  repeater().vm.$emit("add");
  contract = await apply();
  const secondId = contract.customer_information!.loss_payees!.rows[1]!.id;
  expect(secondId).not.toBe(firstId);
  wrapper
    .findAllComponents(Textarea)
    .find((input) => input.attributes("aria-label") === "Loss payee 2 name and address")!
    .vm.$emit("update:modelValue", "Example Finance\n12 Example Road");
  contract = await apply();
  wrapper
    .findAllComponents(InputText)
    .find((input) => input.attributes("aria-label") === "Loss payee 2 interest")!
    .vm.$emit("update:modelValue", "Equipment lender");
  contract = await apply();
  expect(contract.customer_information!.loss_payees!.rows[0]!.name_address).toBeNull();
  repeater().vm.$emit("remove", firstId);
  contract = await apply();
  expect(contract.customer_information!.loss_payees!.rows).toEqual([
    {
      id: secondId,
      name_address: "Example Finance\n12 Example Road",
      interest: "Equipment lender",
    },
  ]);
  expect(contract.customer_information!.current_policies.rows).toEqual([]);
});

it("renders saved rows read-only and rejects synthetic edits and repeater commands", () => {
  const contract = defaultCommercialContract();
  contract.customer_information!.current_policies.rows.push({
    id: "current",
    policy_type: "Commercial",
    broker: null,
    insurer: null,
    expiry_date: "2027-01-01",
    expiring_premium: 1000,
    target_premium: null,
    renewal_offered: false,
  });
  contract.customer_information!.loss_payees!.rows.push({
    id: "payee",
    name_address: "Example Finance\n12 Example Road",
    interest: "Equipment lender",
  });
  render(contract, true);
  wrapper.findAllComponents(Repeater).forEach((repeater) => {
    repeater.vm.$emit("add");
    repeater.vm.$emit("remove", "current");
  });
  wrapper.findAllComponents(YesNo)[0]!.vm.$emit("update:modelValue", true);
  wrapper
    .findAllComponents(InputText)
    .find((input) => input.attributes("aria-label") === "Current policy 1 Broker")!
    .vm.$emit("update:modelValue", "Changed");
  wrapper
    .findAllComponents(Textarea)
    .find((input) => input.attributes("aria-label") === "Loss payee 1 name and address")!
    .vm.$emit("update:modelValue", "Changed");
  wrapper
    .findAllComponents(InputText)
    .find((input) => input.attributes("aria-label") === "Loss payee 1 interest")!
    .vm.$emit("update:modelValue", "Changed");
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
  expect(
    wrapper
      .findAll("input, textarea")
      .every(
        (input) =>
          (input.element instanceof HTMLInputElement ||
            input.element instanceof HTMLTextAreaElement) &&
          (input.element.readOnly || input.element.disabled),
      ),
  ).toBe(true);
  expect(wrapper.find('[aria-label="Remove policy 1"]').exists()).toBe(false);
});

it("records lease agreements, mortgagees, and additional insureds on customer information", async () => {
  render();
  const tenantYesNo = wrapper
    .findAllComponents(YesNo)
    .find((item) => (item.props() as { label: string }).label === "Is the Insured a tenant?")!;
  tenantYesNo.vm.$emit("update:modelValue", true);
  let contract = await apply();
  expect(contract.customer_information?.lease_agreements?.is_tenant).toBe(true);

  const reviewedYesNo = wrapper
    .findAllComponents(YesNo)
    .find(
      (item) =>
        (item.props() as { label: string }).label ===
        "Has the Insured's lease agreement been reviewed?",
    )!;
  reviewedYesNo.vm.$emit("update:modelValue", true);
  contract = await apply();
  expect(contract.customer_information?.lease_agreements?.lease_reviewed).toBe(true);

  const repeaters = wrapper.findAllComponents(Repeater);
  const mortgageesRepeater = repeaters.find(
    (r) => r.find('[role="table"]').attributes("aria-label") === "Mortgagees",
  )!;
  mortgageesRepeater.vm.$emit("add");
  contract = await apply();
  expect(contract.customer_information?.mortgagees?.rows).toHaveLength(1);

  const addInsuredRepeater = repeaters.find(
    (r) => r.find('[role="table"]').attributes("aria-label") === "Additional insureds",
  )!;
  addInsuredRepeater.vm.$emit("add");
  contract = await apply();
  expect(contract.customer_information?.additional_insureds?.rows).toHaveLength(1);
});
