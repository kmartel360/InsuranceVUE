import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { defineComponent, ref } from "vue";
import { flushPromises, shallowMount, type VueWrapper } from "@vue/test-utils";
import fixture from "@/services/__fixtures__/autoCoverageCatalogue.json";
import VehicleCoverageGrid from "../components/VehicleCoverageGrid.vue";
import VehicleCard from "../components/VehicleCard.vue";
import AutoQuoteImportPreview from "../components/AutoQuoteImportPreview.vue";
import AutoPolicyAssetsPage from "./AutoPolicyAssetsPage.vue";
import AutoPolicyNewBusinessPage from "./AutoPolicyNewBusinessPage.vue";

const mocks = vi.hoisted(() => ({
  catalogue: vi.fn(),
  get: vi.fn(),
  update: vi.fn(),
  create: vi.fn(),
  policySave: vi.fn(),
  push: vi.fn(),
  toast: vi.fn(),
  insurers: vi.fn(),
  parse: vi.fn(),
}));
vi.mock("@/services/autoCoverageCatalogueApi", () => ({
  autoCoverageCatalogueApi: { get: mocks.catalogue },
}));
vi.mock("@/services/autoPolicyApi", async (original) => ({
  ...(await original<typeof import("@/services/autoPolicyApi")>()),
  autoApi: {
    getPolicy: mocks.get,
    updateAssets: mocks.update,
    createFull: mocks.create,
    parseQuote: mocks.parse,
  },
}));
vi.mock("@/services/insuranceCompaniesApi", () => ({
  insuranceCompaniesApi: { list: mocks.insurers },
}));
vi.mock("@/services/api", () => ({
  api: { get: vi.fn().mockResolvedValue({ data: {} }) },
}));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toast }) }));
vi.mock("vue-router", () => ({
  useRoute: () => ({ params: { id: "5" }, query: {} }),
  useRouter: () => ({ push: mocks.push, back: vi.fn() }),
}));

let wrapper: VueWrapper;
const draftDate = ref<string | null>(null);
const policyPanel = defineComponent({
  setup(_, { expose }) {
    expose({ save: mocks.policySave, draftStartDate: draftDate });
    return () => null;
  },
});
const global = {
  renderStubDefaultSlot: true,
  stubs: {
    AutoPolicyWorkspace: false,
    VehicleCard: false,
    PolicyInformationPanel: policyPanel,
    Card: { template: "<div><slot name='title'/><slot name='content'/><slot/></div>" },
  },
  directives: { tooltip: {} },
};
function storedPolicy(status = "quote") {
  return {
    id: 5,
    policy_number: "Q5",
    insured_name: "Test",
    policy_status: status,
    start_date: "2026-11-05",
    vehicles: [
      {
        year: 2020,
        make: "Honda",
        model: "Civic",
        ownership: "owned",
        coverages: [
          {
            coverage_code: "tpl",
            is_waived: false,
            limit_amount: 1500000,
            deductible: null,
            endorsements: [],
            notes: null,
          },
          {
            coverage_code: "dcpd",
            is_waived: true,
            limit_amount: null,
            deductible: 2500,
            endorsements: [],
            notes: "keep",
          },
        ],
      },
    ],
    drivers: [],
  };
}
beforeEach(() => {
  draftDate.value = null;
  mocks.catalogue.mockResolvedValue(fixture);
  mocks.get.mockResolvedValue(storedPolicy());
  mocks.update.mockResolvedValue(storedPolicy());
  mocks.policySave.mockResolvedValue(undefined);
  mocks.insurers.mockResolvedValue([]);
});
afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
});
async function click(label: string) {
  wrapper
    .findAllComponents({ name: "Button" })
    .find((button) => button.attributes("label") === label)!
    .vm.$emit("click");
  await flushPromises();
}

describe("production quote catalogue integration", () => {
  it("stages New Business totals without substituting first-car premium or filling missing coverages", async () => {
    mocks.parse.mockResolvedValue({
      schema_version: 2,
      premium: 9500,
      insured_name: "Imported",
      carrier: "Test Carrier",
      effective_date: "2026-11-05",
      drivers: [],
      warnings: ["Carrier rate details require review."],
      vehicles: [
        {
          year: 2022,
          make: "Toyota",
          model: "Camry",
          trim: null,
          vin: null,
          use_code: null,
          annual_km: null,
          business_km: null,
          class_rating: null,
          liability_star: null,
          collision_star: null,
          vehicle_premium: 1200,
          driver_roles: [],
          coverages: [],
        },
      ],
    });
    wrapper = shallowMount(AutoPolicyNewBusinessPage, { global });
    await flushPromises();
    const input = wrapper.find<HTMLInputElement>('input[type="file"]');
    Object.defineProperty(input.element, "files", {
      configurable: true,
      value: [new File(["PDF"], "sample.pdf")],
    });
    await input.trigger("change");
    await flushPromises();
    expect(wrapper.findComponent(VehicleCard).props()).not.toMatchObject({
      modelValue: { make: "Toyota" },
    });
    wrapper.findComponent(AutoQuoteImportPreview).vm.$emit("apply", "replace");
    await flushPromises();
    expect(wrapper.findComponent(VehicleCard).props()).toMatchObject({
      modelValue: {
        make: "Toyota",
        quoted_premium: 1200,
        business_km: 0,
        coverages: [],
        use_code: null,
      },
    });
    expect(wrapper.findComponent({ name: "InputNumber" }).attributes("modelvalue")).toBe("9500");
    expect(wrapper.text()).toContain("Carrier rate details require review.");
    expect(mocks.create).not.toHaveBeenCalled();
  });
  it("preserves saved quote rows on load and save instead of applying current defaults", async () => {
    wrapper = shallowMount(AutoPolicyAssetsPage, { global });
    await flushPromises();
    expect(mocks.catalogue).toHaveBeenCalledWith("2026-11-05");
    const grid = wrapper.findComponent(VehicleCoverageGrid);
    expect(grid.props()).toEqual(
      expect.objectContaining({
        catalogue: fixture,
        modelValue: storedPolicy().vehicles[0]!.coverages,
      }),
    );
    await click("Save");
    expect(mocks.update).toHaveBeenCalledWith(5, storedPolicy().vehicles, []);
  });

  it("does not switch issued assets to catalogue behavior", async () => {
    mocks.get.mockResolvedValue(storedPolicy("bound"));
    wrapper = shallowMount(AutoPolicyAssetsPage, { global });
    await flushPromises();
    expect(mocks.catalogue).not.toHaveBeenCalled();
    expect(wrapper.findComponent(VehicleCoverageGrid).props()).toEqual(
      expect.objectContaining({ catalogue: null }),
    );
    expect(
      wrapper
        .findAllComponents({ name: "Button" })
        .some((button) => button.attributes("label") === "Import from PDF"),
    ).toBe(false);
    expect(wrapper.findComponent(VehicleCoverageGrid).props()).toMatchObject({
      importFile: undefined,
    });
  });

  it.each(["append", "replace"])(
    "previews quote assets and applies %s only after explicit review without saving",
    async (mode) => {
      mocks.parse.mockResolvedValue({
        schema_version: 2,
        premium: 9500,
        insured_name: "Imported",
        carrier: "Test Carrier",
        effective_date: "2026-11-05",
        drivers: [],
        vehicles: [
          {
            year: 2022,
            make: "Toyota",
            model: "Camry",
            trim: null,
            vin: null,
            use_code: null,
            annual_km: null,
            class_rating: null,
            liability_star: null,
            collision_star: null,
            vehicle_premium: null,
            driver_roles: [],
            coverages: [
              {
                coverage_code: "collision",
                is_unrecorded: true,
                is_waived: true,
                endorsements: [],
              },
            ],
          },
        ],
      });
      wrapper = shallowMount(AutoPolicyAssetsPage, { global });
      await flushPromises();
      const input = wrapper.find<HTMLInputElement>('input[type="file"]');
      Object.defineProperty(input.element, "files", {
        configurable: true,
        value: [new File(["PDF"], "sample.pdf")],
      });
      await input.trigger("change");
      await flushPromises();
      expect(wrapper.findAllComponents(VehicleCard)).toHaveLength(1);
      expect(wrapper.findComponent(VehicleCard).props()).toMatchObject({
        modelValue: { make: "Honda" },
      });
      expect(mocks.update).not.toHaveBeenCalled();
      wrapper.findComponent(AutoQuoteImportPreview).vm.$emit("apply", mode);
      await flushPromises();
      expect(wrapper.findAllComponents(VehicleCard)).toHaveLength(mode === "append" ? 2 : 1);
      expect(wrapper.findAllComponents(VehicleCard).at(-1)!.props()).toMatchObject({
        modelValue: {
          make: "Toyota",
          coverages: [],
          quoted_premium: null,
          use_code: null,
        },
      });
      expect(mocks.update).not.toHaveBeenCalled();
      expect(mocks.policySave).not.toHaveBeenCalled();
    },
  );

  it("blocks quote saves and editing if loading fails, then supports retry", async () => {
    mocks.catalogue.mockRejectedValueOnce(new Error("network"));
    wrapper = shallowMount(AutoPolicyAssetsPage, { global });
    await flushPromises();
    expect(wrapper.findComponent(VehicleCoverageGrid).exists()).toBe(false);
    await click("Save");
    expect(mocks.update).not.toHaveBeenCalled();
    mocks.catalogue.mockResolvedValue(fixture);
    await click("Retry catalogue");
    expect(wrapper.findComponent(VehicleCoverageGrid).exists()).toBe(true);
  });

  it("loads definitions for the unsaved Policy Information date without changing stored selections", async () => {
    wrapper = shallowMount(AutoPolicyAssetsPage, { global });
    await flushPromises();
    draftDate.value = "2026-12-01";
    await flushPromises();
    expect(mocks.catalogue).toHaveBeenLastCalledWith("2026-12-01");
    expect(wrapper.findComponent(VehicleCoverageGrid).props()).toEqual(
      expect.objectContaining({
        modelValue: storedPolicy().vehicles[0]!.coverages,
      }),
    );
    expect(mocks.policySave).not.toHaveBeenCalled();
  });

  it("uses catalogue defaults only after choosing the new quote's effective date", async () => {
    wrapper = shallowMount(AutoPolicyNewBusinessPage, { global });
    await flushPromises();
    expect(mocks.catalogue).not.toHaveBeenCalled();
    expect(wrapper.findComponent(VehicleCard).props()).toEqual(
      expect.objectContaining({
        modelValue: expect.objectContaining({ coverages: [] }),
      }),
    );
    wrapper
      .findAllComponents({ name: "DatePicker" })[0]!
      .vm.$emit("update:modelValue", new Date(2026, 10, 5));
    await flushPromises();
    expect(mocks.catalogue).toHaveBeenCalledWith("2026-11-05");
    expect(wrapper.findComponent(VehicleCoverageGrid).props()).toEqual(
      expect.objectContaining({
        modelValue: expect.arrayContaining([
          expect.objectContaining({
            coverage_code: "collision",
            deductible: 1000,
            is_waived: true,
          }),
          expect.objectContaining({
            coverage_code: "opcf27",
            limit_amount: 50000,
            is_waived: true,
          }),
        ]),
      }),
    );
    expect(mocks.create).not.toHaveBeenCalled();
  });
});
