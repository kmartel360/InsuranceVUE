import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Select from "primevue/select";
import Checkbox from "primevue/checkbox";
import Button from "primevue/button";
import InputNumber from "primevue/inputnumber";
import AccidentBenefitsEditor from "@/modules/auto-policy/components/AccidentBenefitsEditor.vue";
import { COVERAGE_META, defaultAccidentBenefits } from "@/services/autoPolicyApi";
import { REWRITE_AUTO_COVERAGES, type RewriteAutoVehicle } from "@/services/policyRewriteApi";
import RewriteAutoCoverageEditor from "./RewriteAutoCoverageEditor.vue";

let wrapper: VueWrapper;
let currentVehicle: RewriteAutoVehicle;
function vehicle(): RewriteAutoVehicle {
  return {
    vehicle_key: "vehicle-one",
    year: 2025,
    make: "Honda",
    model: "Civic",
    coverages: REWRITE_AUTO_COVERAGES.map(([coverage_code]) => ({
      coverage_code,
      state: "unknown",
      limit_amount: null,
      deductible: null,
      endorsements: [],
      notes: null,
    })),
  };
}
function open(value = vehicle()) {
  currentVehicle = value;
  wrapper = mount(RewriteAutoCoverageEditor, {
    props: {
      vehicle: value,
      index: 0,
      "onUpdate:vehicle": (vehicle: RewriteAutoVehicle) => {
        currentVehicle = vehicle;
        void wrapper.setProps({ vehicle });
      },
    },
    global: { plugins: [PrimeVue] },
  });
}
function select(label: string) {
  const found = wrapper.findAllComponents(Select).find((item) => item.props("ariaLabel") === label);
  expect(found, label).toBeDefined();
  return found!;
}
async function set(label: string, value: unknown) {
  select(label).vm.$emit("update:modelValue", value);
  await flushPromises();
}
async function click(label: string) {
  wrapper
    .findAllComponents(Button)
    .find((item) => item.props("label") === label)!
    .vm.$emit("click");
  await flushPromises();
}
function coverage(code: string) {
  return currentVehicle.coverages.find((item) => item.coverage_code === code)!;
}
async function toggle(code: string, enabled: boolean) {
  wrapper
    .findAllComponents(Checkbox)
    .find((item) => item.props("inputId") === `rewrite-vehicle-one-${code}`)!
    .vm.$emit("update:modelValue", enabled);
  await flushPromises();
}
beforeEach(() => {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  vi.stubGlobal(
    "matchMedia",
    vi.fn().mockReturnValue({
      matches: false,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }),
  );
});
afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});

describe("Rewrite Auto coverage parity", () => {
  it("uses every production coverage and endorsement label without defaulting draft values", () => {
    open();
    for (const meta of COVERAGE_META) expect(wrapper.text()).toContain(meta.label);
    expect(wrapper.emitted("update:vehicle")).toBeUndefined();
    expect(coverage("tpl")).toMatchObject({ state: "unknown", limit_amount: null });
    expect(select("tpl limit").props("disabled")).toBe(false);
    expect(wrapper.findComponent(AccidentBenefitsEditor).exists()).toBe(false);
  });

  it("shows production limit and deductible options only where applicable, including zero", async () => {
    open();
    expect(
      select("tpl limit")
        .props("options")!
        .map((item: { value: number }) => item.value),
    ).toEqual([1_000_000, 2_000_000, 5_000_000]);
    expect(
      select("dcpd deductible")
        .props("options")!
        .map((item: { value: number }) => item.value),
    ).toEqual([0, 500, 1000, 2000, 2500, 5000]);
    expect(
      wrapper
        .findAllComponents(Select)
        .some((item) => item.props("ariaLabel") === "tpl deductible"),
    ).toBe(false);
    expect(
      wrapper
        .findAllComponents(Select)
        .some((item) => item.props("ariaLabel") === "collision limit"),
    ).toBe(false);
    await set("tpl status", "included");
    await set("tpl limit", 5_000_000);
    await set("dcpd status", "included");
    await set("dcpd deductible", 0);
    expect(coverage("tpl").limit_amount).toBe(5_000_000);
    expect(coverage("dcpd").deductible).toBe(0);
    expect(coverage("comprehensive").state).toBe("unknown");
  });

  it("retains imported nonstandard limits and deductibles", () => {
    const value = vehicle();
    value.coverages[0] = { coverage_code: "tpl", state: "included", limit_amount: "3000000" };
    value.coverages.push({ coverage_code: "custom", state: "included", limit_amount: "99" });
    open(value);
    expect(select("tpl limit").props("options")).toContainEqual({
      label: "$3,000,000",
      value: 3_000_000,
    });
    expect(currentVehicle).toEqual(value);
  });

  it("enforces physical damage exclusions only on explicit selection and retains their values", async () => {
    open();
    await set("collision status", "included");
    await set("collision deductible", 1000);
    await set("comprehensive status", "included");
    expect(coverage("collision").state).toBe("included");
    await set("all_perils status", "included");
    expect(coverage("collision")).toMatchObject({ state: "excluded", deductible: 1000 });
    expect(coverage("comprehensive").state).toBe("excluded");
    await set("specified_perils status", "included");
    expect(coverage("all_perils").state).toBe("excluded");
    expect(coverage("comprehensive").state).toBe("excluded");
    await set("collision status", "unknown");
    expect(coverage("collision").state).toBe("unknown");
  });

  it("retains loss-of-use and non-owned auto limits through state changes", async () => {
    open();
    await set("loss_of_use status", "included");
    await set("loss_of_use limit", 3000);
    await set("opcf27 status", "included");
    await set("opcf27 limit", 75000);
    await set("loss_of_use status", "excluded");
    expect(coverage("loss_of_use")).toMatchObject({ state: "excluded", limit_amount: 3000 });
    expect(coverage("opcf27")).toMatchObject({ state: "included", limit_amount: 75000 });
  });

  it("requires explicit confirmation of standard Accident Benefits and edits all production options", async () => {
    open();
    await set("accident_benefits status", "included");
    expect(coverage("accident_benefits").notes).toBeNull();
    await click("Use standard benefits");
    expect(JSON.parse(coverage("accident_benefits").notes!)).toEqual(defaultAccidentBenefits());
    const editor = wrapper.findComponent(AccidentBenefitsEditor);
    expect(editor.exists()).toBe(true);
    editor.vm.$emit("update:modelValue", {
      ...defaultAccidentBenefits(),
      med_rehab_upgrade: "1m",
      income_replacement: "1000",
      opcf48: true,
    });
    await flushPromises();
    expect(JSON.parse(coverage("accident_benefits").notes!)).toMatchObject({
      med_rehab_upgrade: "1m",
      income_replacement: "1000",
      opcf48: true,
    });
  });

  it("does not rewrite imported Accident Benefits just by opening the editor", async () => {
    const value = vehicle();
    value.coverages[1] = {
      coverage_code: "accident_benefits",
      state: "included",
      notes: '{"income_replacement":"600","carrier_note":"Keep me"}',
    };
    open(value);
    await flushPromises();
    expect(wrapper.emitted("update:vehicle")).toBeUndefined();
    wrapper.findComponent(AccidentBenefitsEditor).vm.$emit("update:modelValue", {
      ...defaultAccidentBenefits(),
      income_replacement: "800",
    });
    await flushPromises();
    expect(JSON.parse(coverage("accident_benefits").notes!)).toMatchObject({
      income_replacement: "800",
      carrier_note: "Keep me",
    });
    expect(wrapper.emitted("update:vehicle")).toHaveLength(1);
  });

  it.each(["not-json", "null", '{"income_replacement":"not-a-benefit"}', '{"opcf48":"yes"}'])(
    "shows an explicit error and preserves unsupported Accident Benefits notes: %s",
    async (notes) => {
      const value = vehicle();
      value.coverages[1] = { coverage_code: "accident_benefits", state: "included", notes };
      open(value);
      await flushPromises();
      expect(wrapper.text()).toContain("Original notes are preserved");
      expect(wrapper.findComponent(AccidentBenefitsEditor).exists()).toBe(false);
      expect(coverage("accident_benefits").notes).toBe(notes);
      expect(wrapper.emitted("update:vehicle")).toBeUndefined();
    },
  );

  it("recognizes imported OPCF 44 and retains custom endorsement data when editing OPCF 43", async () => {
    const value = vehicle();
    value.coverages[0]!.endorsements = [
      { code: "44", label: "Family Protection" },
      { code: "CUSTOM", label: "Custom wording", wording: "Keep me" },
    ];
    open(value);
    expect(
      wrapper
        .findAllComponents(Checkbox)
        .find((item) => item.props("inputId") === "rewrite-vehicle-one-opcf_44")!
        .props("modelValue"),
    ).toBe(true);
    await toggle("opcf_43", true);
    await set("opcf_43 months", 48);
    expect(coverage("tpl").endorsements).toContainEqual({
      code: "43",
      label: "OPCF 43 – Waiver of Depreciation",
      months: "48",
    });
    await toggle("opcf_44", false);
    expect(coverage("tpl").endorsements).toContainEqual({
      code: "CUSTOM",
      label: "Custom wording",
      wording: "Keep me",
    });
    expect(coverage("tpl").endorsements?.some((item) => item.code === "44")).toBe(false);
    expect(currentVehicle.coverages.every((item) => supportedCoverage(item.coverage_code))).toBe(
      true,
    );
  });

  it("edits a vehicle premium without changing coverage states", async () => {
    open();
    wrapper.findComponent(InputNumber).vm.$emit("update:modelValue", 0);
    await flushPromises();
    expect(currentVehicle.quoted_premium).toBe(0);
    expect(coverage("tpl").state).toBe("unknown");
  });
});
function supportedCoverage(code: string) {
  return REWRITE_AUTO_COVERAGES.some(([candidate]) => candidate === code);
}
