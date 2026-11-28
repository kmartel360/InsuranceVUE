import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { mount } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import RewriteAutoCommercialSupplement from "./RewriteAutoCommercialSupplement.vue";
import type { RewriteAutoCommercialVehicleSupplement } from "@/services/policyRewriteApi";

beforeEach(() => {
  vi.stubGlobal(
    "matchMedia",
    vi.fn().mockReturnValue({
      matches: false,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
    }),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

function mountSupplement(
  modelValue: RewriteAutoCommercialVehicleSupplement = {},
  options: {
    vehicles?: Array<{
      vehicle_key: string;
      year: number | null;
      make: string;
      model: string;
      gvw?: number | null;
    }>;
    readonly?: boolean;
  } = {},
) {
  return mount(RewriteAutoCommercialSupplement, {
    props: {
      modelValue,
      vehicles: options.vehicles ?? [],
      readonly: options.readonly ?? false,
    },
    global: {
      plugins: [PrimeVue],
    },
  });
}

describe("RewriteAutoCommercialSupplement", () => {
  it("warns when a vehicle exceeds 4,500 kg GVW without a CVOR number", () => {
    const missingCvor = mountSupplement(
      {},
      {
        vehicles: [
          { vehicle_key: "v-1", year: 2025, make: "Ford", model: "F-450", gvw: 6350 },
        ],
      },
    );
    expect(missingCvor.text()).toContain("exceed 4,500 kg GVW");
    expect(missingCvor.text()).toContain("CVOR number is required");

    const withCvor = mountSupplement(
      { cvor_number: "123456789" },
      {
        vehicles: [
          { vehicle_key: "v-1", year: 2025, make: "Ford", model: "F-450", gvw: 6350 },
        ],
      },
    );
    expect(withCvor.text()).not.toContain("CVOR number is required");
  });

  it("displays conditional Artisan and U.S. travel sections and radius total", () => {
    const wrapper = mountSupplement({
      operation_types: ["artisan"],
      us_travel: true,
      pct_trips_within_40km: 60,
      pct_trips_41_to_80km: 40,
    });
    expect(wrapper.text()).toContain("Artisan: Average Customer Sites / Workday");
    expect(wrapper.text()).toContain("U.S. States / Cities Visited");
    expect(wrapper.text()).toContain("Total: 100%");
  });

  it("adds and removes mounted equipment entries", async () => {
    const wrapper = mountSupplement({ mounted_equipment: [] });
    const addBtn = wrapper.findAll("button").find((b) => b.text().includes("Add Equipment"));
    expect(addBtn).toBeDefined();
    await addBtn!.trigger("click");

    const emitted = wrapper.emitted("update:modelValue");
    expect(emitted).toBeTruthy();
    const nextValue = emitted![0]![0] as RewriteAutoCommercialVehicleSupplement;
    expect(nextValue.mounted_equipment).toHaveLength(1);
    expect(nextValue.mounted_equipment![0]).toMatchObject({
      ownership: "owned",
      opcf_30_excluded: false,
    });
  });

  it("hides mutation controls in readonly mode", () => {
    const wrapper = mountSupplement(
      {
        nature_of_business: "Electrical contractor",
        mounted_equipment: [{ description: "Snowplow", ownership: "owned", value: 5000 }],
      },
      { readonly: true },
    );
    expect(wrapper.findAll("button").some((b) => b.text().includes("Add Equipment"))).toBe(false);
    expect(wrapper.find('button[aria-label="Remove equipment"]').exists()).toBe(false);
  });
});
