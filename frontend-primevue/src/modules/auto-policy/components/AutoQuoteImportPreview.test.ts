import { describe, expect, it } from "vite-plus/test";
import { shallowMount } from "@vue/test-utils";
import AutoQuoteImportPreview from "./AutoQuoteImportPreview.vue";
import type { AppliedQuoteResult } from "@/services/autoPolicyApi";

const preview: AppliedQuoteResult = {
  schema_version: 2,
  premium: 0,
  insured_name: "Sample Applicant",
  carrier: "Test Carrier",
  effective_date: "2026-11-05",
  vehicles: [],
  drivers: [],
  warnings: ["A suspension is review only; it will not be saved."],
};

describe("shared PDF preview", () => {
  it("shows only recorded benefits, including the corrected death pair, without inventing absent benefits", () => {
    const wrapper = shallowMount(AutoQuoteImportPreview, {
      props: {
        preview: {
          ...preview,
          vehicles: [
            {
              year: 2020,
              make: "Honda",
              model: "Civic",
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
                  coverage_code: "accident_benefits",
                  is_waived: false,
                  endorsements: [],
                  notes: '{"death_benefit":"50k_20k","caregiver_condition":"impairment"}',
                },
              ],
            },
          ],
        },
      },
      global: { renderStubDefaultSlot: true },
    });
    expect(wrapper.text()).toContain("$50,000.00 / $20,000.00");
    expect(wrapper.text()).toContain("All impairments");
    expect(wrapper.text()).not.toContain("non earner");
    wrapper.unmount();
  });
  it("does not apply until explicitly requested, supports append, and can discard", async () => {
    const wrapper = shallowMount(AutoQuoteImportPreview, {
      props: { preview },
      global: { renderStubDefaultSlot: true },
    });
    expect(wrapper.text()).toContain("$0.00");
    expect(wrapper.text()).toContain("will not be saved");
    expect(wrapper.emitted("apply")).toBeUndefined();
    wrapper.findComponent({ name: "Select" }).vm.$emit("update:modelValue", "append");
    wrapper.findAllComponents({ name: "Button" })[0]!.vm.$emit("click");
    expect(wrapper.emitted("apply")).toEqual([["append"]]);
    wrapper.findAllComponents({ name: "Button" })[1]!.vm.$emit("click");
    expect(wrapper.emitted("discard")).toHaveLength(1);
    wrapper.unmount();
  });

  it("defaults to explicitly replacing draft assets, with busy controls disabled", () => {
    const wrapper = shallowMount(AutoQuoteImportPreview, { props: { preview, busy: true } });
    expect(wrapper.findComponent({ name: "Select" }).attributes("disabled")).toBeDefined();
    expect(
      wrapper
        .findAllComponents({ name: "Button" })
        .every((button) => button.attributes("disabled") !== undefined),
    ).toBe(true);
    wrapper.unmount();
  });
});
