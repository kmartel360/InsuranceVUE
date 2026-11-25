import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Select from "primevue/select";
import Tooltip from "primevue/tooltip";
import fixture from "@/services/__fixtures__/autoCoverageCatalogue.json";
import type { AutoCoverageCatalogue } from "@/modules/policy-rewrite/services/autoCoverageCatalogueApi";
import {
  newCatalogueCoverages,
  toggleCatalogueCoverage,
} from "@/modules/policy-rewrite/services/autoCoverageCompatibility";
import {
  newVehicle,
  type AutoVehicleCoverage,
  type AccidentBenefitsOptions,
} from "@/modules/policy-rewrite/services/autoEditor";
import VehicleCoverageGrid from "./RewriteAutoVehicleCoverageGrid.vue";
import AccidentBenefitsEditor from "./RewriteAutoAccidentBenefitsEditor.vue";
import VehicleCard from "./RewriteAutoVehicleCard.vue";

vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: vi.fn() }) }));
const catalogue = fixture as AutoCoverageCatalogue;
let wrapper: VueWrapper;
beforeEach(() => {
  vi.stubGlobal(
    "matchMedia",
    vi.fn().mockReturnValue({
      matches: false,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }),
  );
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
});
afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});
function open(rows = newCatalogueCoverages(catalogue)) {
  wrapper = mount(VehicleCoverageGrid, {
    props: { modelValue: rows, vehicle: newVehicle(), vehicleIdx: 0, catalogue },
    global: { plugins: [PrimeVue], directives: { tooltip: Tooltip } },
  });
  return wrapper;
}
function emitted() {
  return wrapper.emitted("update:modelValue")!.at(-1)![0] as AutoVehicleCoverage[];
}
async function toggle(code: string, value: boolean) {
  const label = catalogue.coverages.find((row) => row.code === code)!.label;
  await wrapper.find(`input[aria-label="${label}"]`).setValue(value);
  await flushPromises();
  await wrapper.setProps({ modelValue: emitted() });
}
describe("catalogue-aware coverage grid", () => {
  it("embeds a single compact benefits editor after endorsements and preserves toggles", async () => {
    open();
    await wrapper.setProps({ embedded: true });
    expect(wrapper.findAllComponents(AccidentBenefitsEditor)).toHaveLength(1);
    expect(wrapper.findComponent(AccidentBenefitsEditor).props()).toMatchObject({ compact: true });
    expect(wrapper.find(".coverage-grid-embedded").exists()).toBe(true);
    expect(wrapper.text().indexOf("Endorsements")).toBeLessThan(
      wrapper.text().indexOf("Accident Benefits"),
    );
    expect(wrapper.emitted("update:modelValue")).toBeUndefined();
    await toggle("collision", true);
    await toggle("dcpd", false);
    const label = catalogue.coverages.find((row) => row.code === "collision")!.label;
    expect(wrapper.find(`input[aria-label="${label}"]`).attributes("disabled")).toBeDefined();
  });

  it("keeps compact layout opt-in and places coverage controls under the vehicle collapse", async () => {
    const populatedVehicle = { ...newVehicle(), year: 2027, make: "Honda", model: "Civic" };
    wrapper = mount(VehicleCard, {
      props: { modelValue: populatedVehicle, index: 0, compact: true },
      slots: { coverages: '<div data-test="embedded-controls">Coverage controls</div>' },
      global: { plugins: [PrimeVue], directives: { tooltip: Tooltip } },
    });
    expect(wrapper.find(".vehicle-edit-columns [data-test='embedded-controls']").isVisible()).toBe(
      true,
    );
    expect(wrapper.find(".vehicle-edit-columns .vehicle-details-pane").exists()).toBe(true);
    expect(wrapper.find(".vehicle-edit-columns [data-test='embedded-controls']").isVisible()).toBe(
      true,
    );
    await wrapper.find(".p-card-title > div").trigger("click");
    expect(wrapper.find("[data-test='embedded-controls']").isVisible()).toBe(false);
    expect(wrapper.emitted("update:modelValue")).toBeUndefined();
  });

  it("retains catalogue OPCF 49 and standalone OPCF 48 when an issued editor changes another row", async () => {
    const rows = toggleCatalogueCoverage(
      newCatalogueCoverages(catalogue),
      "dcpd",
      false,
      catalogue,
      "owned",
      {},
    );
    open(rows);
    await wrapper.setProps({ catalogue: null });
    expect(wrapper.findComponent(AccidentBenefitsEditor).props()).toEqual(
      expect.objectContaining({ standaloneOpcf48: true }),
    );
    const tpl = wrapper
      .findAllComponents(Select)
      .find((select) => select.props("modelValue") === 2000000)!;
    tpl.vm.$emit("update:modelValue", 3000000);
    await flushPromises();
    expect(emitted().find((row) => row.coverage_code === "dcpd")!.is_waived).toBe(true);
    expect(emitted().find((row) => row.coverage_code === "opcf48")).toEqual(
      rows.find((row) => row.coverage_code === "opcf48"),
    );
  });
  it("does not mutate or emit on mount and retains unknown rows after another edit", async () => {
    const rows = [
      ...newCatalogueCoverages(catalogue),
      {
        coverage_code: "carrier_extra",
        limit_amount: 12345,
        deductible: null,
        is_waived: false,
        endorsements: [],
        notes: "original",
      },
    ];
    open(rows);
    await flushPromises();
    expect(wrapper.emitted("update:modelValue")).toBeUndefined();
    expect(wrapper.text()).toContain("carrier_extra");
    await toggle("collision", true);
    expect(emitted().find((row) => row.coverage_code === "carrier_extra")).toEqual(rows.at(-1));
  });

  it("disables physical damage and OPCF 20 after a DCPD decline", async () => {
    open();
    await toggle("collision", true);
    await toggle("dcpd", false);
    for (const code of ["collision", "all_perils", "loss_of_use"]) {
      const label = catalogue.coverages.find((row) => row.code === code)!.label;
      expect(wrapper.find(`input[aria-label="${label}"]`).attributes("disabled")).toBeDefined();
    }
    expect(emitted().find((row) => row.coverage_code === "collision")!.deductible).toBe(1000);
  });

  it("keeps a legacy Family Protection limit independent of liability", async () => {
    const rows = newCatalogueCoverages(catalogue);
    const family = rows.find((row) => row.coverage_code === "opcf_44")!;
    family.notes = null;
    family.limit_amount = 1000000;
    open(rows);
    wrapper
      .findAllComponents(Select)
      .find((select) => select.props("modelValue") === 2000000)!
      .vm.$emit("update:modelValue", 3000000);
    await flushPromises();
    expect(emitted().find((row) => row.coverage_code === "opcf_44")!.limit_amount).toBe(1000000);
  });

  it("follows liability by default without a user-facing follow-limit checkbox", async () => {
    open();
    expect(wrapper.text()).not.toContain("Follow liability limit");
    wrapper
      .findAllComponents(Select)
      .find((select) => select.props("modelValue") === 2000000)!
      .vm.$emit("update:modelValue", 3000000);
    await flushPromises();
    expect(emitted().find((row) => row.coverage_code === "opcf_44")!.limit_amount).toBe(3000000);
  });

  it("preserves partial legacy AB notes and unknown fields when one benefit changes", async () => {
    const rows = newCatalogueCoverages(catalogue).filter((row) => row.coverage_code !== "opcf48");
    rows.find((row) => row.coverage_code === "accident_benefits")!.notes =
      '{"death_benefit":"20k_10k","opcf48":true,"carrier_extra":"keep"}';
    open(rows);
    await flushPromises();
    expect(wrapper.emitted("update:modelValue")).toBeUndefined();
    expect(wrapper.text()).toContain("recorded value");
    const editor = wrapper.findComponent(AccidentBenefitsEditor);
    const props = editor.props() as { modelValue: AccidentBenefitsOptions; legacyOpcf48: boolean };
    expect(props.legacyOpcf48).toBe(true);
    editor.vm.$emit("update:modelValue", { ...props.modelValue, indexation: true });
    await flushPromises();
    expect(
      JSON.parse(emitted().find((row) => row.coverage_code === "accident_benefits")!.notes!),
    ).toEqual({
      death_benefit: "20k_10k",
      opcf48: true,
      carrier_extra: "keep",
      indexation: true,
    });
    expect(emitted().filter((row) => row.coverage_code === "opcf48")).toHaveLength(0);
  });

  it("disallows None for historical required benefits while preserving a recorded None", async () => {
    const historical = structuredClone(catalogue);
    historical.benefits.find((benefit) => benefit.code === "income_replacement")!.required = true;
    open();
    await wrapper.setProps({ catalogue: historical });
    const income = wrapper
      .findAllComponents(Select)
      .find((select) => select.props("modelValue") === "400")!;
    expect(income.props("options")!.some((option) => option.value === "none")).toBe(false);
  });

  it("shows missing benefits as unrecorded and records an explicit None without filling other fields", async () => {
    const rows = newCatalogueCoverages(catalogue);
    rows.find((row) => row.coverage_code === "accident_benefits")!.notes =
      '{"death_benefit":"25k_10k"}';
    open(rows);
    const nonEarner = wrapper
      .findAllComponents(Select)
      .find((select) => select.props("options")?.some((option) => option.value === "185"))!;
    expect(nonEarner.props("modelValue")).toBeUndefined();
    nonEarner.vm.$emit("update:modelValue", "none");
    await flushPromises();
    expect(
      JSON.parse(emitted().find((row) => row.coverage_code === "accident_benefits")!.notes!),
    ).toEqual({
      death_benefit: "25k_10k",
      non_earner: "none",
    });
  });

  it("adds, displays, and removes endorsement packages (PAK) and activates bundled coverages", async () => {
    const rows = newCatalogueCoverages(catalogue);
    wrapper = mount(VehicleCoverageGrid, {
      props: {
        modelValue: rows,
        vehicle: {
          ...newVehicle(),
          endorsement_packages: [],
        },
        vehicleIdx: 0,
        catalogue,
      },
      global: { plugins: [PrimeVue], directives: { tooltip: Tooltip } },
    });
    const addSelect = wrapper
      .findAllComponents(Select)
      .find((select) => select.props("placeholder") === "+ Add PAK")!;
    addSelect.vm.$emit("update:modelValue", "PAK6");
    await flushPromises();
    const updatedVehicle = wrapper.emitted("update:vehicle")!.at(-1)![0] as ReturnType<
      typeof newVehicle
    >;
    expect(updatedVehicle.endorsement_packages).toEqual([
      {
        code: "PAK6",
        label: null,
        items: ["20", "27"],
        coverage_codes: ["loss_of_use", "opcf27"],
        quoted_premium: null,
      },
    ]);
    const updatedCoverages = emitted();
    expect(updatedCoverages.find((row) => row.coverage_code === "opcf27")!.is_waived).toBe(false);

    await wrapper.setProps({ vehicle: updatedVehicle, modelValue: updatedCoverages });
    expect(wrapper.text()).toContain("PAK6");
    expect(wrapper.text()).toContain("Bundled in PAK6");

    await wrapper.find('button[aria-label="Remove PAK6"]').trigger("click");
    await flushPromises();
    const afterRemove = wrapper.emitted("update:vehicle")!.at(-1)![0] as ReturnType<
      typeof newVehicle
    >;
    expect(afterRemove.endorsement_packages).toEqual([]);
  });
});
