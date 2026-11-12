import { afterEach, expect, it } from "vite-plus/test";
import { mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Checkbox from "primevue/checkbox";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import {
  defaultCommercialLocationCoverages,
  type RewriteCommercialLocationCoverages,
} from "@/services/policyRewriteApi";
import Coverages from "./RewriteCommercialLocationCoverages.vue";

let wrapper: VueWrapper;
afterEach(() => wrapper?.unmount());

function render(modelValue = defaultCommercialLocationCoverages(), readonly = false) {
  wrapper = mount(Coverages, {
    props: { modelValue, readonly },
    global: { plugins: [PrimeVue] },
  });
  return wrapper;
}

function latest(): RewriteCommercialLocationCoverages {
  const updates = wrapper.emitted<[RewriteCommercialLocationCoverages]>("update:modelValue");
  return updates![updates!.length - 1]![0];
}

it("preserves row checkboxes, non-applicable cells, labels and spacers from the builder", () => {
  render();
  const broadForm = wrapper
    .findAll('[role="row"]')
    .find((tr) => tr.text().includes("Broad Form/All Risk"))!;
  expect(broadForm.findComponent(Checkbox).exists()).toBe(true);
  expect(broadForm.findComponent(InputNumber).exists()).toBe(false);
  const equipment = wrapper
    .findAll('[role="row"]')
    .find(
      (tr) =>
        tr.find('[role="rowheader"]').exists() &&
        tr.find('[role="rowheader"]').text() === "Equipment",
    )!;
  expect(equipment.findComponent(Checkbox).exists()).toBe(false);
  expect(equipment.findAllComponents(InputNumber)).toHaveLength(2);
  const settlement = wrapper
    .findAll('[role="row"]')
    .find(
      (tr) =>
        tr.find('[role="rowheader"]').exists() &&
        tr.find('[role="rowheader"]').text() === "Basis of Loss Settlement:",
    )!;
  expect(settlement.find("input").exists()).toBe(false);
  expect(wrapper.findAll('.coverage-spacer[aria-hidden="true"]')).toHaveLength(2);
});

it("updates only the selected coverage and retains amounts when unchecked", async () => {
  const original = defaultCommercialLocationCoverages();
  original.coverages.building = { included: true, deductible: 1000, limit: 1000000 };
  original.coverages.contents = { limit: 200000 };
  render(original);
  wrapper.findComponent(Checkbox).vm.$emit("update:modelValue", true);
  expect(latest().coverages.broad_form).toEqual({ included: true });
  await wrapper.setProps({ modelValue: latest() });
  wrapper.findAllComponents(Checkbox)[2]!.vm.$emit("update:modelValue", false);
  expect(latest().coverages.building).toEqual({
    included: false,
    deductible: 1000,
    limit: 1000000,
  });
  expect(latest().coverages.contents).toEqual({ limit: 200000 });
  await wrapper.setProps({ modelValue: latest() });
  const building = wrapper
    .findAll('[role="row"]')
    .find(
      (tr) =>
        tr.find('[role="rowheader"]').exists() &&
        tr.find('[role="rowheader"]').text() === "Building",
    )!;
  expect(
    building
      .findAll("input")
      .filter((input) => input.attributes("type") !== "checkbox")
      .every((input) => input.element.disabled),
  ).toBe(true);
  expect(original.coverages.broad_form).toBeUndefined();
  expect(original.coverages.building.included).toBe(true);
});

it("keeps laptop count/value separate and supports clearing money and co-insurance", async () => {
  render();
  const laptopInputs = wrapper
    .findAllComponents(InputNumber)
    .filter((input) => input.find("input").attributes("id")?.includes("laptop_"));
  expect(laptopInputs).toHaveLength(2);
  laptopInputs[0]!.vm.$emit("update:modelValue", 4);
  await wrapper.setProps({ modelValue: latest() });
  laptopInputs[1]!.vm.$emit("update:modelValue", 6500.25);
  expect(latest()).toMatchObject({ laptop_count: 4, laptop_value: 6500.25, coverages: {} });
  await wrapper.setProps({ modelValue: latest() });
  const active = latest();
  await wrapper.setProps({
    modelValue: { ...active, coverages: { building: { included: true } } },
  });
  const deductible = wrapper
    .findAllComponents(InputNumber)
    .find((input) => input.find("input").attributes("aria-label") === "Building deductible")!;
  deductible.vm.$emit("update:modelValue", 0);
  expect(latest().coverages.building?.deductible).toBe(0);
  await wrapper.setProps({ modelValue: latest() });
  deductible.vm.$emit("update:modelValue", null);
  expect(latest().coverages.building?.deductible).toBeNull();
  const coinsurance = wrapper
    .findAllComponents(InputText)
    .find((input) => input.attributes("aria-label") === "Building co-insurance")!;
  coinsurance.vm.$emit("update:modelValue", "80%");
  expect(latest().coverages.building?.co_insurance).toBe("80%");
  await wrapper.setProps({ modelValue: latest() });
  coinsurance.vm.$emit("update:modelValue", "");
  expect(latest().coverages.building?.co_insurance).toBeNull();
});

it("switches location models without leaking answers and guards all read-only updates", async () => {
  const first = defaultCommercialLocationCoverages();
  first.coverages.building = { limit: 1000000 };
  render(first);
  const second = defaultCommercialLocationCoverages();
  second.coverages.building = { limit: 2000000 };
  await wrapper.setProps({ modelValue: second, readonly: true });
  expect(
    wrapper.findAll("input").every((input) => input.element.readOnly || input.element.disabled),
  ).toBe(true);
  wrapper.findComponent(Checkbox).vm.$emit("update:modelValue", true);
  wrapper
    .findAllComponents(InputNumber)
    .forEach((input) => input.vm.$emit("update:modelValue", 99));
  wrapper.findComponent(InputText).vm.$emit("update:modelValue", "90%");
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
  expect(first.coverages.building.limit).toBe(1000000);
  expect(second.coverages.building.limit).toBe(2000000);
});
