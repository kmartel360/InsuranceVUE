import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import MultiSelect from "primevue/multiselect";
import Select from "primevue/select";
import {
  defaultCommercialContract,
  defaultCommercialLocation,
  type RewriteCommercialContract,
  type RewriteCommercialLocationCoverages,
} from "@/services/policyRewriteApi";
import Locations from "./RewriteCommercialLocations.vue";
import Information from "./RewriteCommercialLocationInformation.vue";
import Field from "./RewriteCommercialLocationField.vue";
import YesNo from "./RewriteCommercialYesNo.vue";
import Coverages from "./RewriteCommercialLocationCoverages.vue";

const confirmation = vi.hoisted(() => ({
  require: vi.fn<(options: { accept?: () => void }) => void>(),
}));
vi.mock("primevue/useconfirm", () => ({ useConfirm: () => confirmation }));
let wrapper: VueWrapper;
beforeEach(() => {
  confirmation.require.mockReset();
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

function render(modelValue = defaultCommercialContract(), readonly = false) {
  wrapper = mount(Locations, { props: { modelValue, readonly }, global: { plugins: [PrimeVue] } });
}
function latest(): RewriteCommercialContract {
  const updates = wrapper.emitted<[RewriteCommercialContract]>("update:modelValue")!;
  return updates[updates.length - 1]![0];
}
function button(label: string) {
  return wrapper.findAllComponents(Button).find((item) => item.props("label") === label)!;
}
function field(label: string) {
  return wrapper
    .findAllComponents(Field)
    .find((item) => propsOf<{ label: string }>(item).label === label)!;
}
function propsOf<T>(component: VueWrapper): T {
  return component.props() as T;
}

it("adds stable locations to old contracts and keeps information/coverage isolated when switching", async () => {
  const original = defaultCommercialContract();
  delete original.locations;
  render(original);
  expect(wrapper.text()).toContain("No locations have been recorded");
  await button("Add location").trigger("click");
  await wrapper.setProps({ modelValue: latest() });
  const firstId = latest().locations![0]!.location_id;
  field("Occupied As").findComponent(InputText).vm.$emit("update:modelValue", "Workshop");
  await wrapper.setProps({ modelValue: latest() });
  wrapper.findComponent(Coverages).vm.$emit("update:modelValue", {
    coverages: { building: { included: true, limit: 500000 } },
    laptop_count: 2,
    laptop_value: 3000,
  });
  await wrapper.setProps({ modelValue: latest() });
  await button("Add location").trigger("click");
  await wrapper.setProps({ modelValue: latest() });
  const secondId = latest().locations![1]!.location_id;
  expect(secondId).not.toBe(firstId);
  expect(field("Occupied As").findComponent(InputText).props("modelValue")).toBeNull();
  field("Occupied As").findComponent(InputText).vm.$emit("update:modelValue", "Warehouse");
  await wrapper.setProps({ modelValue: latest() });
  field("Annual Revenue (Location)")
    .findComponent(InputText)
    .vm.$emit("update:modelValue", "160000");
  await wrapper.setProps({ modelValue: latest() });
  expect(latest().locations![0]!.information.occupied_as).toBe("Workshop");
  expect(latest().locations![1]!.information.annual_revenue).toBe("160000");
  expect(latest().locations![1]!.coverages.coverages).toEqual({});
  wrapper.findComponent(Select).vm.$emit("update:modelValue", firstId);
  await wrapper.vm.$nextTick();
  expect(field("Occupied As").findComponent(InputText).props("modelValue")).toBe("Workshop");
  expect(
    propsOf<{ modelValue: RewriteCommercialLocationCoverages }>(wrapper.findComponent(Coverages))
      .modelValue.coverages.building?.limit,
  ).toBe(500000);
  expect(original.locations).toBeUndefined();
});

it("configures all commercial location dropdowns and new construction/protection/exposure fields", async () => {
  const contract = defaultCommercialContract();
  contract.locations = [defaultCommercialLocation()];
  render(contract);
  for (const title of [
    "Construction Details",
    "Protection and Occupancy",
    "Occupancy & Exposures",
    "Will Any Renovations Be Undertaken?",
  ])
    expect(wrapper.text()).toContain(title);
  expect(wrapper.find(".location-top").exists()).toBe(true);
  expect(wrapper.find(".layout-exposures").exists()).toBe(true);

  // No unconfigured placeholder dropdowns remain
  expect(
    wrapper
      .findAllComponents(Select)
      .filter((select) => select.props("placeholder") === "Options to be configured"),
  ).toHaveLength(0);

  // Broker Assessment now includes Poor
  const assessmentOptions = field("Broker Assessment")
    .findComponent(Select)
    .props("options") as Array<{ label: string; value: string }>;
  expect(assessmentOptions.map((o) => o.value)).toContain("poor");

  // Previously unconfigured selects are enabled and populated with application choices
  const exteriorWalls = field("Exterior Walls").findComponent(Select);
  expect(exteriorWalls.props("disabled")).toBe(false);
  expect(exteriorWalls.props("filter")).toBe(true);
  expect(
    (exteriorWalls.props("options") as Array<{ value: string }>).map((o) => o.value),
  ).toContain("Poured Concrete");
  exteriorWalls.vm.$emit("update:modelValue", "Poured Concrete");
  await wrapper.setProps({ modelValue: latest() });
  expect(latest().locations![0]!.information.exterior_walls).toBe("Poured Concrete");

  const roofingUpdate = field("Roofing Update Details").findComponent(Select);
  expect(roofingUpdate.props("disabled")).toBe(false);
  expect(roofingUpdate.props("options")).toEqual([
    { label: "Complete", value: "complete" },
    { label: "Partial", value: "partial" },
  ]);

  // Burglar Alarm Other reveals description input conditionally
  expect(
    wrapper
      .findAllComponents(Field)
      .some((item) => propsOf<{ label: string }>(item).label === "Burglar Alarm — Other (Describe)"),
  ).toBe(false);
  field("Burglar Alarm Type").findComponent(Select).vm.$emit("update:modelValue", "Other (Describe)");
  await wrapper.setProps({ modelValue: latest() });
  expect(
    wrapper
      .findAllComponents(Field)
      .some((item) => propsOf<{ label: string }>(item).label === "Burglar Alarm — Other (Describe)"),
  ).toBe(true);

  // Other Protection multi-select combines chosen PDF options with optional custom notes
  const otherProt = field("Other Protection");
  otherProt
    .findComponent(MultiSelect)
    .vm.$emit("update:modelValue", ["Doors – deadbolt", "Surveillance cameras"]);
  await wrapper.setProps({ modelValue: latest() });
  expect(latest().locations![0]!.information.other_protection).toBe(
    "Doors – deadbolt; Surveillance cameras",
  );

  // New location fields save cleanly
  field("Stories").findComponent(InputText).vm.$emit("update:modelValue", "2");
  await wrapper.setProps({ modelValue: latest() });
  field("Year Built").findComponent(InputText).vm.$emit("update:modelValue", "1998");
  await wrapper.setProps({ modelValue: latest() });
  field("Sprinkler Coverage %").findComponent(InputText).vm.$emit("update:modelValue", "100");
  await wrapper.setProps({ modelValue: latest() });
  field("Clear all directions").findComponent(Checkbox).vm.$emit("update:modelValue", true);
  await wrapper.setProps({ modelValue: latest() });
  expect(latest().locations![0]!.information).toMatchObject({
    stories: "2",
    year_built: "1998",
    sprinkler_coverage_percent: "100",
    exposures_clear_all_directions: true,
  });
});

it("preserves source conditional answers and native visit/renovation dates", async () => {
  const contract = defaultCommercialContract();
  contract.locations = [defaultCommercialLocation()];
  render(contract);
  field("Has Broker Visited").findComponent(YesNo).vm.$emit("update:modelValue", true);
  await wrapper.setProps({ modelValue: latest() });
  field("If yes, specify").findAllComponents(Checkbox)[0]!.vm.$emit("update:modelValue", true);
  await wrapper.setProps({ modelValue: latest() });
  field("Date of Visit").findComponent(InputText).vm.$emit("update:modelValue", "2024-02-29");
  await wrapper.setProps({ modelValue: latest() });
  field("Has Broker Visited").findComponent(YesNo).vm.$emit("update:modelValue", false);
  await wrapper.setProps({ modelValue: latest() });
  expect(
    wrapper
      .findAllComponents(Field)
      .some((item) => propsOf<{ label: string }>(item).label === "If yes, specify"),
  ).toBe(false);
  expect(latest().locations![0]!.information.visit_areas).toEqual(["inside"]);
  expect(latest().locations![0]!.information.visit_date).toBe("2024-02-29");
  field("Will the insured be operational in this building on effective date?")
    .findComponent(YesNo)
    .vm.$emit("update:modelValue", false);
  await wrapper.setProps({ modelValue: latest() });
  field("If no, please explain")
    .findComponent(InputText)
    .vm.$emit("update:modelValue", "Not yet open");
  await wrapper.setProps({ modelValue: latest() });
  field("Will the insured be operational in this building on effective date?")
    .findComponent(YesNo)
    .vm.$emit("update:modelValue", true);
  await wrapper.setProps({ modelValue: latest() });
  expect(latest().locations![0]!.information.not_operational_explanation).toBe("Not yet open");
  expect(field("Start Date").findComponent(InputText).attributes("type")).toBe("date");
});

it("confirms location removal, retains the other location and handles removing the last", async () => {
  const contract = defaultCommercialContract();
  const first = defaultCommercialLocation(),
    second = defaultCommercialLocation();
  second.coverages.coverages.building = { included: true, limit: 900000 };
  contract.locations = [first, second];
  render(contract);
  await button("Remove location").trigger("click");
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
  confirmation.require.mock.calls.at(-1)![0].accept?.();
  await wrapper.setProps({ modelValue: latest() });
  expect(latest().locations).toEqual([second]);
  expect(
    propsOf<{ modelValue: RewriteCommercialLocationCoverages }>(wrapper.findComponent(Coverages))
      .modelValue.coverages.building?.limit,
  ).toBe(900000);
  await button("Remove location").trigger("click");
  confirmation.require.mock.calls.at(-1)![0].accept?.();
  await wrapper.setProps({ modelValue: latest() });
  expect(latest().locations).toEqual([]);
  expect(wrapper.findComponent(Information).exists()).toBe(false);
});

it("allows read-only location navigation while guarding edits and removal callbacks", async () => {
  const contract = defaultCommercialContract();
  const first = defaultCommercialLocation(),
    second = defaultCommercialLocation();
  second.information.occupied_as = "Warehouse";
  contract.locations = [first, second];
  render(contract);
  await button("Remove location").trigger("click");
  await wrapper.setProps({ readonly: true });
  confirmation.require.mock.calls.at(-1)![0].accept?.();
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
  wrapper.findComponent(Select).vm.$emit("update:modelValue", second.location_id);
  await wrapper.vm.$nextTick();
  expect(field("Occupied As").findComponent(InputText).props("modelValue")).toBe("Warehouse");
  expect(
    wrapper
      .findAllComponents(Button)
      .some((item) => ["Add location", "Remove location"].includes(item.props("label") ?? "")),
  ).toBe(false);
  expect(
    wrapper
      .findAll("input")
      .filter(
        (input) =>
          input.element.type !== "checkbox" && input.element.getAttribute("role") !== "combobox",
      )
      .every((input) => input.element.readOnly || input.element.disabled),
  ).toBe(true);
  wrapper
    .findAllComponents(InputText)
    .forEach((input) => input.vm.$emit("update:modelValue", "Changed"));
  wrapper
    .findAllComponents(InputNumber)
    .forEach((input) => input.vm.$emit("update:modelValue", 99));
  wrapper.findAllComponents(YesNo).forEach((input) => input.vm.$emit("update:modelValue", true));
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
});
