import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Checkbox from "primevue/checkbox";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import {
  defaultCommercialBusinessInterruption,
  defaultCommercialEquipmentBreakdown,
  type RewriteCommercialBusinessInterruption,
  type RewriteCommercialEquipmentBreakdown,
} from "@/services/policyRewriteApi";
import BusinessInterruption from "./RewriteCommercialBusinessInterruption.vue";
import EquipmentBreakdown from "./RewriteCommercialEquipmentBreakdown.vue";
import YesNo from "./RewriteCommercialYesNo.vue";
import Repeater from "./RewriteCommercialCustomerRepeater.vue";
import {
  defaultCommercialContract,
  type RewriteCommercialContract,
} from "@/services/policyRewriteApi";
import NonLocation from "./RewriteCommercialNonLocationCoverages.vue";
import Liability from "./RewriteCommercialLiability.vue";

let wrapper: VueWrapper;
beforeEach(() => {
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
});
afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});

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
    "Contractor's equipment schedule",
    "Tool Floater",
    "Tools exceeding $1,000 schedule",
    "Installation Floater",
    "Crime Coverage",
    "Business Interruption",
    "Equipment Breakdown",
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

it.each([false, true])(
  "expands sections independently without changing answers (readonly: %s)",
  async (readonly) => {
    const model = defaultCommercialContract();
    model.non_location_coverages = {
      multi_peril: {},
      crime: { employee_dishonesty: { included: true, limit: 25000 } },
    };
    wrapper = mount(NonLocation, {
      props: { modelValue: model, readonly },
      global: { plugins: [PrimeVue] },
    });
    const sections = wrapper.findAll("details");
    expect(sections.map((section) => section.find("summary").text())).toEqual([
      "Multi-Peril Coverage",
      "Crime Coverage",
      "Business Interruption",
      "Equipment Breakdown (also referred to as Boiler & Machinery)",
    ]);
    expect(sections.every((section) => section.element.open)).toBe(true);
    const crimeInput = money("Section #1 - Employee Dishonesty limit").find("input").element;
    for (const section of sections) {
      await section.find("summary").trigger("click");
      expect(section.element.open).toBe(false);
    }
    await sections[1]!.find("summary").trigger("click");
    expect(sections.map((section) => section.element.open)).toEqual([false, true, false, false]);
    expect(money("Section #1 - Employee Dishonesty limit").find("input").element).toBe(crimeInput);
    expect(
      (money("Section #1 - Employee Dishonesty limit").props() as { modelValue: number })
        .modelValue,
    ).toBe(25000);
    expect(wrapper.emitted("update:modelValue")).toBeUndefined();
  },
);

it("preserves Liability layout and independently records insurance types, options, amounts and crane text", async () => {
  const original = defaultCommercialContract();
  delete original.liability;
  wrapper = mount(Liability, {
    props: { modelValue: original },
    global: { plugins: [PrimeVue] },
  });
  expect(wrapper.find(".liability-columns").exists()).toBe(true);
  const checkboxRows = wrapper.findAll(".checkbox-row");
  expect(checkboxRows).toHaveLength(23);
  for (const checkboxRow of checkboxRows) {
    const checkbox = checkboxRow.findComponent(Checkbox);
    const label = checkboxRow.find("label");
    expect(checkbox.element.nextElementSibling).toBe(label.element);
    expect(label.attributes("for")).toBe(checkbox.find("input").attributes("id"));
  }
  for (const input of wrapper.findAll(".field-row > input")) {
    expect(input.element.previousElementSibling?.tagName).toBe("LABEL");
  }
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

it("records independent Auto and Excess policies on older commercial contracts without changing financials", async () => {
  const original = defaultCommercialContract();
  delete original.liability;
  wrapper = mount(Liability, {
    props: { modelValue: original },
    global: { plugins: [PrimeVue] },
  });
  const insurer = (name: string) =>
    wrapper
      .findAllComponents(InputText)
      .find((input) => input.attributes("aria-label") === `${name} Insurance Company`)!;
  insurer("Auto Insurance").vm.$emit("update:modelValue", "Auto insurer");
  await wrapper.setProps({ modelValue: latest() });
  insurer("Excess Insurance").vm.$emit("update:modelValue", "Excess insurer");
  await wrapper.setProps({ modelValue: latest() });
  money("Bodily Injury and Property Damage Combined limit").vm.$emit("update:modelValue", 2000000);
  await wrapper.setProps({ modelValue: latest() });
  const include = wrapper
    .findAllComponents(Checkbox)
    .find((checkbox) =>
      checkbox.find("input").attributes("id")?.endsWith("-auto_insurance-included"),
    )!;
  include.vm.$emit("update:modelValue", true);
  await wrapper.setProps({ modelValue: latest() });
  include.vm.$emit("update:modelValue", false);
  expect(latest().liability).toMatchObject({
    auto_insurance: {
      included: false,
      insurer: "Auto insurer",
      coverages: { combined_liability: { limit: 2000000 } },
    },
    excess_insurance: { insurer: "Excess insurer", coverages: {} },
  });
  expect(original.liability).toBeUndefined();
  expect(Object.keys(latest()).sort()).toEqual([...Object.keys(original), "liability"].sort());
});

it("locks the other-policy metadata, certificate selections and limits in read-only views", () => {
  wrapper = mount(Liability, {
    props: { modelValue: defaultCommercialContract(), readonly: true },
    global: { plugins: [PrimeVue] },
  });
  const insurer = wrapper
    .findAllComponents(InputText)
    .find((input) => input.attributes("aria-label") === "Auto Insurance Insurance Company")!;
  expect(
    wrapper.get<HTMLInputElement>('input[aria-label="Auto Insurance Insurance Company"]').element
      .readOnly,
  ).toBe(true);
  insurer.vm.$emit("update:modelValue", "Forbidden update");
  const include = wrapper
    .findAllComponents(Checkbox)
    .find((checkbox) =>
      checkbox.find("input").attributes("id")?.endsWith("-excess_insurance-included"),
    )!;
  include.vm.$emit("update:modelValue", true);
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
});

it("keeps profits forms and periods exclusive while retaining inactive limits and payroll answers", async () => {
  const original = defaultCommercialBusinessInterruption();
  wrapper = mount(BusinessInterruption, {
    props: { modelValue: original },
    global: { plugins: [PrimeVue] },
  });
  async function apply() {
    const updates = wrapper.emitted<[RewriteCommercialBusinessInterruption]>("update:modelValue")!;
    const value = updates.at(-1)![0];
    await wrapper.setProps({ modelValue: value });
    return value;
  }
  const checks = wrapper.findAllComponents(Checkbox);
  const basis = checks.find(
    (check) => check.element.parentElement?.textContent?.trim() === "Profits - Specified Limit",
  )!;
  basis.vm.$emit("update:modelValue", true);
  await apply();
  const periods: VueWrapper[] = wrapper
    .find('[role="group"][aria-label="Profits - Specified Limit period of indemnity"]')
    .findAllComponents(Checkbox);
  periods[0]!.vm.$emit("update:modelValue", true);
  await apply();
  periods[1]!.vm.$emit("update:modelValue", true);
  expect((await apply()).specified_limit.indemnity_months).toBe(18);
  expect(
    periods.filter((check) => (check.props() as { modelValue: boolean }).modelValue),
  ).toHaveLength(1);
  money("Profits - Specified Limit limit").vm.$emit("update:modelValue", 500000);
  await apply();
  const payroll = checks.filter(
    (check) => check.element.parentElement?.textContent?.trim() === "Include Ordinary Payroll",
  )[1]!;
  payroll.vm.$emit("update:modelValue", true);
  await apply();
  const payroll90 = checks.find(
    (check) =>
      check.find("input").attributes("aria-label") ===
      "Profits - Specified Limit ordinary payroll 90 days",
  )!;
  payroll90.vm.$emit("update:modelValue", true);
  await apply();
  money("Profits - Specified Limit ordinary payroll 90 days limit").vm.$emit(
    "update:modelValue",
    100000,
  );
  await apply();
  checks
    .find(
      (check) =>
        check.find("input").attributes("aria-label") ===
        "Profits - Specified Limit ordinary payroll 180 days",
    )!
    .vm.$emit("update:modelValue", true);
  expect((await apply()).specified_limit.payroll_days).toBe(180);
  checks
    .find(
      (check) =>
        check.element.parentElement?.textContent?.trim() === "Profits - Actual Loss Sustained",
    )!
    .vm.$emit("update:modelValue", true);
  const value = await apply();
  expect(value.basis).toBe("actual_loss_sustained");
  expect(value.specified_limit).toMatchObject({
    limit: 500000,
    indemnity_months: 18,
    payroll_days: 180,
    payroll_90_limit: 100000,
  });
  expect(money("Profits - Specified Limit limit").find("input").element.disabled).toBe(true);
  expect(original.basis).toBeNull();
  expect(original.specified_limit.limit).toBeNull();
});

it("keeps equipment alarm questions visible below the threshold and after declining spoilage", async () => {
  const original = defaultCommercialEquipmentBreakdown();
  wrapper = mount(EquipmentBreakdown, {
    props: { modelValue: original },
    global: { plugins: [PrimeVue] },
  });
  async function apply() {
    const updates = wrapper.emitted<[RewriteCommercialEquipmentBreakdown]>("update:modelValue")!;
    const value = updates.at(-1)![0];
    await wrapper.setProps({ modelValue: value });
    return value;
  }
  expect(wrapper.findAllComponents(YesNo)).toHaveLength(3);
  wrapper.findComponent(YesNo).vm.$emit("update:modelValue", false);
  await apply();
  const spoilage = wrapper.findAllComponents(Checkbox)[2]!;
  spoilage.vm.$emit("update:modelValue", true);
  await apply();
  money("Consequential Loss (Spoilage) required limit").vm.$emit("update:modelValue", 25000);
  await apply();
  spoilage.vm.$emit("update:modelValue", false);
  const value = await apply();
  expect(value).toMatchObject({
    consequential_loss: false,
    spoilage_limit: 25000,
    temperature_rise_alarms: false,
  });
  expect(wrapper.findAllComponents(YesNo)).toHaveLength(3);
  expect(money("Consequential Loss (Spoilage) required limit").find("input").element.disabled).toBe(
    true,
  );
  expect(original.temperature_rise_alarms).toBeNull();
});

it("merges image-derived coverages into older contracts without replacing existing non-location answers", async () => {
  const contract = defaultCommercialContract();
  contract.non_location_coverages!.crime.form_a = { included: true };
  wrapper = mount(NonLocation, {
    props: { modelValue: contract },
    global: { plugins: [PrimeVue] },
  });
  const business = defaultCommercialBusinessInterruption();
  business.basis = "specified_limit";
  business.specified_limit.limit = 200000;
  wrapper.findComponent(BusinessInterruption).vm.$emit("update:modelValue", business);
  await wrapper.setProps({ modelValue: latest() });
  const equipment = defaultCommercialEquipmentBreakdown();
  equipment.included = true;
  equipment.limit = 1000000;
  wrapper.findComponent(EquipmentBreakdown).vm.$emit("update:modelValue", equipment);
  expect(latest().non_location_coverages).toEqual({
    multi_peril: {},
    crime: { form_a: { included: true } },
    business_interruption: business,
    equipment_breakdown: equipment,
  });
  expect(contract.non_location_coverages!.business_interruption).toBeUndefined();
});

it("records equipment and tool schedules on non-location coverages and Step 2 liability add-ons", async () => {
  wrapper = mount(NonLocation, {
    props: { modelValue: defaultCommercialContract() },
    global: { plugins: [PrimeVue] },
  });
  const repeaters = wrapper.findAllComponents(Repeater);
  const equipmentRepeater = repeaters.find(
    (r) => r.find('[role="table"]').attributes("aria-label") === "Contractor's equipment schedule",
  )!;
  equipmentRepeater.vm.$emit("add");
  let contract = latest();
  expect(contract.non_location_coverages?.equipment_schedule).toHaveLength(1);
  await wrapper.setProps({ modelValue: contract });

  const toolRepeater = wrapper
    .findAllComponents(Repeater)
    .find(
      (r) => r.find('[role="table"]').attributes("aria-label") === "Tools exceeding $1,000 schedule",
    )!;
  toolRepeater.vm.$emit("add");
  contract = latest();
  expect(contract.non_location_coverages?.tool_schedule).toHaveLength(1);

  wrapper.unmount();
  wrapper = mount(Liability, {
    props: { modelValue: defaultCommercialContract() },
    global: { plugins: [PrimeVue] },
  });
  const deductibleSelect = wrapper
    .findAllComponents(Select)
    .find((s) => String(s.props("inputId") ?? "").endsWith("-deductible-basis"))!;
  deductibleSelect.vm.$emit("update:modelValue", "combined_pd_bi");
  contract = latest();
  expect(contract.liability?.deductible_basis).toBe("combined_pd_bi");
  await wrapper.setProps({ modelValue: contract });

  wrapper
    .findAllComponents(Checkbox)
    .find((c) => String(c.props("inputId") ?? "").endsWith("-cyber_privacy_breach"))!
    .vm.$emit("update:modelValue", true);
  contract = latest();
  expect(contract.liability?.options?.cyber_privacy_breach).toBe(true);
  await wrapper.setProps({ modelValue: contract });

  row("Umbrella Liability (Deductible / SIR & Limit)")
    .findComponent(Checkbox)
    .vm.$emit("update:modelValue", true);
  await wrapper.setProps({ modelValue: latest() });
  money("Umbrella Liability (Deductible / SIR & Limit) limit").vm.$emit(
    "update:modelValue",
    5000000,
  );
  contract = latest();
  expect(contract.liability?.coverages?.umbrella_liability?.included).toBe(true);
  expect(contract.liability?.coverages?.umbrella_liability?.limit).toBe(5000000);
});
