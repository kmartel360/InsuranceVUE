import { afterEach, expect, it } from "vite-plus/test";
import { mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Checkbox from "primevue/checkbox";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import {
  defaultCommercialContract,
  type RewriteCommercialContract,
} from "@/services/policyRewriteApi";
import Operations from "./RewriteCommercialOperations.vue";
import YesNo from "./RewriteCommercialYesNo.vue";
import Repeater from "./RewriteCommercialCustomerRepeater.vue";

let wrapper: VueWrapper;
afterEach(() => wrapper?.unmount());
function open(contract = defaultCommercialContract(), readonly = false) {
  wrapper = mount(Operations, {
    props: { modelValue: contract, readonly },
    global: { plugins: [PrimeVue] },
  });
}
async function applyUpdate() {
  const updates = wrapper.emitted<[RewriteCommercialContract]>("update:modelValue")!;
  const value = updates.at(-1)![0];
  await wrapper.setProps({ modelValue: value });
  return value;
}

it("preserves source groups, left checkboxes, blank initial revenue row and foreign free-text control", () => {
  const original = defaultCommercialContract();
  delete original.operations;
  open(original);
  expect(wrapper.findAll("h3").map((title) => title.text())).toEqual([
    "Operations of Insured",
    "Operations and Revenue",
    "Work Subcontracted to Others",
    "Employees & WSIB",
    "High Hazard Operations",
    "DESIGN EXPOSURE",
    "XCU (EXPLOSION, COLLAPSE, UNDERGROUND)",
    "Operations in USA",
    "OPERATIONS IN FOREIGN COUNTRIES OTHER THAN USA",
    "Professional Liability Exposure",
    "Revenue",
  ]);
  expect(wrapper.findAll(".hazard-grid .checkbox-row")).toHaveLength(25);
  for (const row of wrapper.findAll(".checkbox-row")) {
    expect(row.element.firstElementChild?.classList.contains("p-checkbox")).toBe(true);
  }
  expect(wrapper.findAll('[role="table"] [role="rowheader"]')).toHaveLength(1);
  expect(wrapper.find('[role="table"] button').attributes("disabled")).toBeDefined();
  expect(wrapper.find('[id$="-foreign_operations"]').element.tagName).toBe("INPUT");
  expect(wrapper.find('[id$="-description"]').attributes("id")).toBeDefined();
  expect(original.operations).toBeUndefined();
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
});

it("keeps Yes/No answers exclusive and retains details when answers change", async () => {
  open();
  const subcontract = wrapper.find(
    '[role="group"][aria-label="Are sub-contractors hired by the insured"]',
  );
  const choices = subcontract.findComponent(YesNo);
  choices.vm.$emit("update:modelValue", true);
  await applyUpdate();
  choices.vm.$emit("update:modelValue", false);
  expect((await applyUpdate()).operations!.subcontractors_hired).toEqual(["no"]);
  choices.vm.$emit("update:modelValue", null);
  expect((await applyUpdate()).operations!.subcontractors_hired).toEqual([]);
  const details = wrapper
    .findAllComponents(InputText)
    .find((field) => field.attributes("id")?.endsWith("-other-business"))!;
  details.vm.$emit("update:modelValue", "Retained secondary operations");
  await applyUpdate();
  wrapper.findComponent(YesNo).vm.$emit("update:modelValue", false);
  const value = await applyUpdate();
  expect(value.operations!.other_business_operations).toBe(false);
  expect(value.operations!.other_business_details).toBe("Retained secondary operations");
  expect(wrapper.find('[id$="-other-business"]').exists()).toBe(true);
  const hazard = wrapper.find(".hazard-grid").findComponent(Checkbox);
  hazard.vm.$emit("update:modelValue", true);
  expect((await applyUpdate()).operations!.high_hazards).toEqual({ airport: true });
  hazard.vm.$emit("update:modelValue", false);
  expect((await applyUpdate()).operations!.high_hazards).toEqual({ airport: false });
  const professional = wrapper
    .findAll(".commercial-coverage-group")
    .at(-2)!
    .findAllComponents(Checkbox);
  for (const checkbox of professional) {
    checkbox.vm.$emit("update:modelValue", true);
    await applyUpdate();
  }
  expect(
    (wrapper.props() as { modelValue: RewriteCommercialContract }).modelValue.operations!
      .professional_liability,
  ).toEqual({
    covered_elsewhere: true,
    seeking_coverage: true,
    without_coverage: true,
  });
});

it("adds and removes stable revenue rows, preserves free text and enforces the source 1-10 limits", async () => {
  open();
  const repeater = wrapper.findComponent(Repeater);
  const initialId = (wrapper.props() as { modelValue: RewriteCommercialContract }).modelValue
    .operations!.revenue_rows[0]!.id;
  repeater.vm.$emit("remove", initialId);
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
  repeater.vm.$emit("add");
  let contract = await applyUpdate();
  const secondId = contract.operations!.revenue_rows[1]!.id;
  expect(secondId).not.toBe(initialId);
  const revenue = wrapper
    .findAllComponents(InputText)
    .find((field) => field.attributes("aria-label") === "Operation 2 estimated gross revenue")!;
  revenue.vm.$emit("update:modelValue", "Approx. $250,000");
  await applyUpdate();
  repeater.vm.$emit("remove", initialId);
  contract = await applyUpdate();
  expect(contract.operations!.revenue_rows).toEqual([
    { id: secondId, description: null, estimated_gross_revenue: "Approx. $250,000" },
  ]);
  for (let count = 1; count < 10; count++) {
    repeater.vm.$emit("add");
    contract = await applyUpdate();
  }
  const before = wrapper.emitted("update:modelValue")!.length;
  repeater.vm.$emit("add");
  expect(wrapper.emitted("update:modelValue")).toHaveLength(before);
  expect(contract.operations!.revenue_rows).toHaveLength(10);
  expect(new Set(contract.operations!.revenue_rows.map((row) => row.id)).size).toBe(10);
  expect(
    wrapper
      .findAll("button")
      .find((button) => button.text() === "Add Item")!
      .attributes("disabled"),
  ).toBeDefined();
});

it("locks all operation answers and guards synthetic read-only edits", () => {
  open(defaultCommercialContract(), true);
  expect(wrapper.findAll("button").filter((button) => button.text() === "Add Item")).toHaveLength(
    0,
  );
  expect(
    wrapper.findAll("input, textarea").every((control) => {
      const element = control.element as HTMLInputElement | HTMLTextAreaElement;
      return element.disabled || element.readOnly;
    }),
  ).toBe(true);
  for (const checkbox of wrapper.findAllComponents(Checkbox))
    checkbox.vm.$emit("update:modelValue", true);
  for (const input of wrapper.findAllComponents(InputText))
    input.vm.$emit("update:modelValue", "Changed");
  wrapper.findComponent(Textarea).vm.$emit("update:modelValue", "Changed");
  wrapper.findComponent(YesNo).vm.$emit("update:modelValue", true);
  wrapper.findComponent(Repeater).vm.$emit("add");
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
});

it("records employee headcount, payroll, and conditional WSIB details", async () => {
  open();
  const ft = wrapper
    .findAllComponents(InputText)
    .find((input) => input.attributes("id")?.endsWith("-emp-ft"))!;
  ft.vm.$emit("update:modelValue", "6");
  let contract = await applyUpdate();
  expect(contract.operations!.employees?.full_time).toBe("6");

  const wsib = wrapper
    .findAllComponents(YesNo)
    .find((item) => (item.props() as { label: string }).label === "Are all employees covered by WSIB?")!;
  wsib.vm.$emit("update:modelValue", false);
  contract = await applyUpdate();
  expect(contract.operations!.employees?.wsib_covered).toBe(false);

  const wsibDetails = wrapper
    .findAllComponents(Textarea)
    .find((item) => item.attributes("id")?.endsWith("-wsib-details"))!;
  wsibDetails.vm.$emit("update:modelValue", "2 clerical staff");
  contract = await applyUpdate();
  expect(contract.operations!.employees?.wsib_not_covered_details).toBe("2 clerical staff");
});
