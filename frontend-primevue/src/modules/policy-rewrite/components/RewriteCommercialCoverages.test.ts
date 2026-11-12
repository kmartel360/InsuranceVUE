import { afterEach, expect, it } from "vite-plus/test";
import { mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Checkbox from "primevue/checkbox";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import {
  defaultCommercialContract,
  type RewriteCommercialContract,
} from "@/services/policyRewriteApi";
import NonLocation from "./RewriteCommercialNonLocationCoverages.vue";
import Liability from "./RewriteCommercialLiability.vue";
import LocationPreview from "./RewriteCommercialLocationCoveragePreview.vue";

let wrapper: VueWrapper;
afterEach(() => wrapper?.unmount());

function latest(): RewriteCommercialContract {
  const updates = wrapper.emitted<[RewriteCommercialContract]>("update:modelValue")!;
  return updates[updates.length - 1]![0];
}
function row(label: string) {
  return wrapper
    .findAll('[role="row"]')
    .find(
      (item) =>
        item.find('[role="rowheader"]').exists() &&
        item.find('[role="rowheader"]').text() === label,
    )!;
}
function money(label: string) {
  return wrapper
    .findAllComponents(InputNumber)
    .find((input) => input.find("input").attributes("aria-label") === label)!;
}

it("preserves Multi-Peril and Crime tables, checkbox-only and limit-only cells and blank rows", () => {
  wrapper = mount(NonLocation, {
    props: { modelValue: defaultCommercialContract() },
    global: { plugins: [PrimeVue] },
  });
  expect(wrapper.findAll('[role="table"]').map((table) => table.attributes("aria-label"))).toEqual([
    "Contractors Equipment Floater",
    "Tool Floater",
    "Installation Floater",
    "Crime Coverage",
  ]);
  expect(row("RC").findAllComponents(InputNumber)).toHaveLength(0);
  expect(row("Rented/Borrowed Equipment Extension $").findAllComponents(InputNumber)).toHaveLength(
    1,
  );
  expect(row("Section #1 - Employee Dishonesty").findAllComponents(InputNumber)).toHaveLength(2);
  expect(row("Form A").findComponent(Checkbox).exists()).toBe(true);
  expect(row("Form B").findComponent(Checkbox).exists()).toBe(true);
  expect(wrapper.findAll('.amount-spacer[aria-hidden="true"]')).toHaveLength(2);
});

it("edits distinct coverage rows on older contracts and retains amounts when unchecked", async () => {
  const original = defaultCommercialContract();
  delete original.non_location_coverages;
  wrapper = mount(NonLocation, {
    props: { modelValue: original },
    global: { plugins: [PrimeVue] },
  });
  row("Form A").findComponent(Checkbox).vm.$emit("update:modelValue", true);
  await wrapper.setProps({ modelValue: latest() });
  row("Form B").findComponent(Checkbox).vm.$emit("update:modelValue", true);
  await wrapper.setProps({ modelValue: latest() });
  row("Contractor's Equipment Floater").findComponent(Checkbox).vm.$emit("update:modelValue", true);
  await wrapper.setProps({ modelValue: latest() });
  money("Contractor's Equipment Floater deductible").vm.$emit("update:modelValue", 0);
  await wrapper.setProps({ modelValue: latest() });
  money("Contractor's Equipment Floater limit").vm.$emit("update:modelValue", 25000);
  await wrapper.setProps({ modelValue: latest() });
  row("Contractor's Equipment Floater")
    .findComponent(Checkbox)
    .vm.$emit("update:modelValue", false);
  expect(latest().non_location_coverages).toEqual({
    multi_peril: { contractors_equipment: { included: false, deductible: 0, limit: 25000 } },
    crime: { form_a: { included: true }, form_b: { included: true } },
  });
  await wrapper.setProps({ modelValue: latest() });
  expect(
    row("Contractor's Equipment Floater")
      .findAll("input")
      .slice(1)
      .every((input) => input.element.disabled),
  ).toBe(true);
  expect(original.non_location_coverages).toBeUndefined();
  row("Contractor's Equipment Floater").findComponent(Checkbox).vm.$emit("update:modelValue", true);
  await wrapper.setProps({ modelValue: latest() });
  money("Contractor's Equipment Floater limit").vm.$emit("update:modelValue", null);
  expect(latest().non_location_coverages?.multi_peril.contractors_equipment?.limit).toBeNull();
});

it("preserves Liability layout and independently records insurance types, options, amounts and crane text", async () => {
  const original = defaultCommercialContract();
  delete original.liability;
  wrapper = mount(Liability, {
    props: { modelValue: original },
    global: { plugins: [PrimeVue] },
  });
  expect(wrapper.find(".liability-columns").exists()).toBe(true);
  expect(row("General Aggregate").findComponent(Checkbox).exists()).toBe(false);
  expect(row("Personal Injury Liability").findComponent(Checkbox).exists()).toBe(true);
  expect(wrapper.findAll('.amount-spacer[aria-hidden="true"]')).toHaveLength(2);
  const types = wrapper.find(".insurance-types").findAllComponents(Checkbox);
  types[0]!.vm.$emit("update:modelValue", true);
  await wrapper.setProps({ modelValue: latest() });
  types[1]!.vm.$emit("update:modelValue", true);
  await wrapper.setProps({ modelValue: latest() });
  expect(latest().liability?.commercial_liability_type).toEqual(["claims_made", "occurrence"]);
  types[0]!.vm.$emit("update:modelValue", false);
  await wrapper.setProps({ modelValue: latest() });
  money("General Aggregate limit").vm.$emit("update:modelValue", 5000000);
  await wrapper.setProps({ modelValue: latest() });
  const crane = wrapper
    .findAllComponents(InputText)
    .find((input) => input.attributes("id")?.endsWith("-crane_jobs_per_year"))!;
  crane.vm.$emit("update:modelValue", "Approximately 12");
  await wrapper.setProps({ modelValue: latest() });
  const craneCheckbox = wrapper
    .findAllComponents(Checkbox)
    .find((input) => input.find("input").attributes("id")?.endsWith("-crane_hoist"))!;
  craneCheckbox.vm.$emit("update:modelValue", true);
  await wrapper.setProps({ modelValue: latest() });
  craneCheckbox.vm.$emit("update:modelValue", false);
  expect(latest().liability).toMatchObject({
    commercial_liability_type: ["occurrence"],
    options: { crane_hoist: false },
    coverages: { general_aggregate: { limit: 5000000 } },
    crane_jobs_per_year: "Approximately 12",
  });
  expect(original.liability).toBeUndefined();
});

it.each([NonLocation, Liability])(
  "guards read-only coverage answers and renders locked controls",
  (component) => {
    wrapper = mount(component, {
      props: { modelValue: defaultCommercialContract(), readonly: true },
      global: { plugins: [PrimeVue] },
    });
    expect(
      wrapper.findAll("input").every((input) => input.element.disabled || input.element.readOnly),
    ).toBe(true);
    wrapper
      .findAllComponents(Checkbox)
      .forEach((input) => input.vm.$emit("update:modelValue", true));
    wrapper
      .findAllComponents(InputNumber)
      .forEach((input) => input.vm.$emit("update:modelValue", 99));
    wrapper
      .findAllComponents(InputText)
      .forEach((input) => input.vm.$emit("update:modelValue", "Changed"));
    expect(wrapper.emitted("update:modelValue")).toBeUndefined();
  },
);

it("shows Location Coverage only as an explicitly unsaved, read-only preview", () => {
  wrapper = mount(LocationPreview, { global: { plugins: [PrimeVue] } });
  expect(wrapper.text()).toContain("Layout preview only");
  expect(wrapper.text()).toContain("no location coverage answers are saved");
  expect(wrapper.findAll('[role="table"]')).toHaveLength(4);
  expect(
    wrapper.findAll("input").every((input) => input.element.disabled || input.element.readOnly),
  ).toBe(true);
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
});
