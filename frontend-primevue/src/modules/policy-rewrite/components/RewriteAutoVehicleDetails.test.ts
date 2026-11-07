import { describe, expect, it } from "vite-plus/test";
import { mount } from "@vue/test-utils";
import type { RewriteAutoVehicle } from "@/services/policyRewriteApi";
import RewriteAutoVehicleDetails from "./RewriteAutoVehicleDetails.vue";

function vehicle(): RewriteAutoVehicle {
  return {
    vehicle_key: "saved-1",
    year: 2022,
    make: "Honda",
    model: "Civic",
    ownership: "owned",
    vin: "TESTVIN",
    business_km: 0,
    coverages: [
      { coverage_code: "tpl", state: "included", limit_amount: "2000000" },
      { coverage_code: "collision", state: "unknown" },
      { coverage_code: "opcf_23a", state: "excluded" },
      { coverage_code: "opcf_5a", state: "excluded" },
      {
        coverage_code: "accident_benefits",
        state: "included",
        notes: '{"income_replacement":"800"}',
      },
    ],
  };
}
describe("Legacy-style saved vehicle presentation", () => {
  it("groups recorded details and coverages without dumping storage fields or empty lender data", () => {
    const saved = vehicle();
    const before = structuredClone(saved);
    const wrapper = mount(RewriteAutoVehicleDetails, { props: { vehicle: saved } });
    expect(wrapper.find('[aria-label="Vehicle Details"]').text()).toContain(
      "Year / Make / Model2022 Honda Civic",
    );
    expect(wrapper.text()).toContain("Business KM (Annual)0 km");
    expect(wrapper.text()).toContain("CollisionNot recorded");
    expect(wrapper.text()).toContain("$2,000,000.00 limit");
    expect(wrapper.text()).toContain("$800 / week");
    expect(wrapper.find('[aria-label="Saved lienholder"]').exists()).toBe(false);
    expect(wrapper.text()).not.toContain("Lienholder");
    expect(wrapper.text()).not.toContain("Permission to Rent");
    expect(wrapper.text()).not.toContain("Vehicle key");
    expect(wrapper.text()).not.toContain("saved-1");
    expect(saved).toEqual(before);
  });
  it.each(["financed", "leased"] as const)(
    "shows saved %s lender details and interest coverage",
    (ownership) => {
      const saved = {
        ...vehicle(),
        ownership,
        lienholder_name: "Saved Finance",
        lienholder_address: "10 Saved Street",
        lienholder_city: "Ottawa",
        lienholder_province: "ON",
        lienholder_postal: "K1A 0B1",
      };
      const wrapper = mount(RewriteAutoVehicleDetails, { props: { vehicle: saved } });
      const lender = wrapper.find('[aria-label="Saved lienholder"]');
      expect(lender.text()).toContain(
        ownership === "leased" ? "Lessor" : "Additional Interest / Lienholder",
      );
      expect(lender.text()).toContain("Saved Finance");
      expect(lender.text()).toContain("Ottawa, ON, K1A 0B1");
      expect(wrapper.text()).toContain("OPCF 23A");
    },
  );
  it("retains recorded interest coverage even without a saved lender", () => {
    const saved = vehicle();
    saved.coverages[2]!.state = "included";
    const wrapper = mount(RewriteAutoVehicleDetails, { props: { vehicle: saved } });
    expect(wrapper.text()).toContain("OPCF 23A");
    expect(wrapper.find('[aria-label="Saved lienholder"]').exists()).toBe(false);
  });
  it("keeps excluded coverage notes visible rather than hiding saved evidence", () => {
    const saved = vehicle();
    saved.coverages[2]!.notes = "Saved insurer explanation";
    const wrapper = mount(RewriteAutoVehicleDetails, { props: { vehicle: saved } });
    expect(wrapper.text()).toContain("Saved insurer explanation");
    expect(wrapper.text()).toContain("Not included");
  });
  it("shows commercial fields only in their commercial section and preserves zero values", () => {
    const saved = {
      ...vehicle(),
      is_commercial: true,
      use_class: 35 as const,
      pleasure_pct: 0,
      business_pct: 100,
      normal_radius: 0,
      gvw: 3500,
    };
    const wrapper = mount(RewriteAutoVehicleDetails, { props: { vehicle: saved } });
    const commercial = wrapper.find('[aria-label="Commercial Details"]');
    expect(commercial.text()).toContain("Class 35");
    expect(commercial.text()).toContain("Pleasure Use0%");
    expect(commercial.text()).toContain("Normal Radius0 km");
    expect(commercial.text()).toContain("3,500 kg");
  });
  it("preserves partial lender addresses and free-text benefits", () => {
    const saved = { ...vehicle(), lienholder_address: "Saved address only" };
    saved.coverages[4]!.notes = "{Not structured benefits";
    const wrapper = mount(RewriteAutoVehicleDetails, { props: { vehicle: saved } });
    expect(wrapper.find('[aria-label="Saved lienholder"]').text()).toContain("Saved address only");
    expect(wrapper.text()).toContain("{Not structured benefits");
  });
  it("does not invent missing coverages", () => {
    const wrapper = mount(RewriteAutoVehicleDetails, {
      props: { vehicle: { ...vehicle(), coverages: [] } },
    });
    expect(wrapper.text()).toContain("No coverages recorded");
    expect(wrapper.text()).not.toContain("Third-party liability");
  });
});
