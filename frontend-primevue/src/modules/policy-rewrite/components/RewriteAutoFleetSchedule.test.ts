import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import RewriteAutoFleetSchedule from "./RewriteAutoFleetSchedule.vue";
import type { RewriteAutoFleetSchedule as FleetScheduleModel } from "@/services/policyRewriteApi";

let wrapper: VueWrapper | undefined;

beforeEach(() => {
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    value: vi.fn().mockImplementation((query: string) => ({
      matches: false,
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  });
});

afterEach(() => {
  wrapper?.unmount();
  wrapper = undefined;
});

describe("RewriteAutoFleetSchedule", () => {
  it("computes live fleet KPIs, 5+ threshold badge, and aggregate loss ratio", () => {
    const model: FleetScheduleModel = {
      endorsement_basis: "opcf_21b_blanket",
      blanket_tpl_limit: 5_000_000,
      blanket_all_perils_deductible: 2500,
      loss_experience: [
        { policy_year: "2024-2025", earned_premium: 50000, claims_count: 2, incurred_losses: 15000 },
        { policy_year: "2023-2024", earned_premium: 50000, claims_count: 1, incurred_losses: 10000 },
      ],
    };
    const vehicles = Array.from({ length: 5 }, (_, idx) => ({
      vehicle_key: `v-${idx + 1}`,
      year: 2024,
      make: "Ford",
      model: "F-550",
      gvw: idx < 3 ? 8845 : 3500,
      purchase_price: 80000,
    }));

    wrapper = mount(RewriteAutoFleetSchedule, {
      props: { modelValue: model, vehicles },
      global: { plugins: [PrimeVue] },
    });

    const text = wrapper.text();
    expect(text).toContain("5+ Fleet Qualified");
    expect(text).toContain("25.0%");
    expect(text).toContain("$400,000");

    const applyBtn = wrapper
      .findAll("button")
      .find((btn) => btn.text().includes("Apply Blanket Coverages to All Vehicles"));
    expect(applyBtn).toBeTruthy();
    applyBtn!.trigger("click");
    expect(wrapper.emitted("apply-blanket")).toHaveLength(1);
  });

  it("shows Ontario <5 unit notice when under 5 vehicles", () => {
    wrapper = mount(RewriteAutoFleetSchedule, {
      props: {
        modelValue: {},
        vehicles: [{ vehicle_key: "v-1", year: 2024, make: "Ram", model: "3500", gvw: 5500 }],
      },
      global: { plugins: [PrimeVue] },
    });
    expect(wrapper.text()).toContain("< 5 Units");
    expect(wrapper.text()).toContain("at least 5 vehicles");
  });
});
