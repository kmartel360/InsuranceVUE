import { afterEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import { defineComponent, h, type PropType } from "vue";
import PrimeVue from "primevue/config";
import ConfirmationService from "primevue/confirmationservice";
import Button from "primevue/button";
import type {
  AutoCarrierOfferingProfile,
  AutoOfferingCatalogue,
} from "@/services/autoOfferingsApi";
import AutoCarrierOfferingMatrixPanel from "./AutoCarrierOfferingMatrixPanel.vue";

const mocks = vi.hoisted(() => ({
  getCatalogue: vi.fn(),
  getForCompany: vi.fn(),
  saveForCompany: vi.fn(),
  applyPreset: vi.fn(),
}));

vi.mock("@/services/autoOfferingsApi", () => ({
  autoOfferingsApi: {
    getCatalogue: mocks.getCatalogue,
    getForCompany: mocks.getForCompany,
    saveForCompany: mocks.saveForCompany,
    applyPreset: mocks.applyPreset,
  },
}));

vi.mock("@/stores/auth", () => ({
  useAuthStore: () => ({
    isAdmin: true,
    hasPermission: () => true,
  }),
}));

const sampleCatalogue: AutoOfferingCatalogue = {
  schema_version: 1,
  jurisdiction: "ON",
  product: "private_passenger_auto",
  market_segments: ["standard", "non_standard"],
  policy_term_options: [6, 12],
  ab_scopes: ["vehicle", "policy", "hybrid", "unverified"],
  availability_statuses: [
    "available",
    "bundled_only",
    "built_in",
    "grandfathered",
    "unavailable",
    "unverified",
  ],
  groups: ["core", "physical_damage", "endorsement", "protection"],
  scopes: ["vehicle", "policy", "operator"],
  limit_units: ["cad", "days"],
  bundle_kinds: ["mandatory_bundle", "fixed_package", "discount_bundle"],
  pak_codes: ["PAK5", "PAK6", "PAK7", "PAK8"],
  definitions: [
    {
      code: "tpl",
      label: "Third-Party Liability (BI/PD)",
      group: "core",
      default_scope: "vehicle",
      supports_limits: true,
      limit_unit: "cad",
      limit_presets: [1000000, 2000000, 5000000],
      supports_day_limits: false,
      day_limit_presets: [],
      supports_deductibles: false,
      deductible_presets: [],
      supports_durations: false,
      duration_month_presets: [],
      aliases: [],
    },
    {
      code: "loss_of_use",
      label: "OPCF 20 - Loss of Use / Transportation Replacement",
      group: "endorsement",
      default_scope: "vehicle",
      supports_limits: true,
      limit_unit: "cad",
      limit_presets: [1500, 2000, 2500, 5000],
      supports_day_limits: true,
      day_limit_presets: [30, 45, 60],
      supports_deductibles: false,
      deductible_presets: [],
      supports_durations: false,
      duration_month_presets: [],
      aliases: [],
    },
    {
      code: "opcf27",
      label: "OPCF 27 - Non-Owned Automobile Liability",
      group: "endorsement",
      default_scope: "vehicle",
      supports_limits: true,
      limit_unit: "cad",
      limit_presets: [50000, 75000, 100000],
      supports_day_limits: false,
      day_limit_presets: [],
      supports_deductibles: true,
      deductible_presets: [300, 500],
      supports_durations: false,
      duration_month_presets: [],
      aliases: [],
    },
    {
      code: "accident_forgiveness",
      label: "Accident Forgiveness / Rating Waiver",
      group: "protection",
      default_scope: "vehicle",
      supports_limits: false,
      limit_unit: "cad",
      limit_presets: [],
      supports_day_limits: false,
      day_limit_presets: [],
      supports_deductibles: false,
      deductible_presets: [],
      supports_durations: false,
      duration_month_presets: [],
      aliases: [],
    },
  ],
};

function makeProfile(overrides: Partial<AutoCarrierOfferingProfile> = {}): AutoCarrierOfferingProfile {
  return {
    insurance_company_id: 1,
    insurance_company_name: "Aviva",
    is_configured: true,
    has_preset: true,
    preset_key: "Aviva",
    schema_version: 1,
    jurisdiction: "ON",
    product: "private_passenger_auto",
    market_segment: "standard",
    policy_terms_months: [6, 12],
    ab_scope: "vehicle",
    ab_death_funeral_coupled: true,
    notes: "Aviva Ontario PPA matrix",
    updated_by: "admin@example.com",
    created_at: "2026-11-27T10:00:00",
    updated_at: "2026-11-27T10:00:00",
    offerings: [
      {
        code: "tpl",
        availability: "available",
        scope: "vehicle",
        carrier_form_code: null,
        carrier_label: null,
        limit_unit: "cad",
        allowed_limits: [1000000, 2000000, 5000000],
        limit_range: null,
        allowed_deductibles: [],
        deductible_range: null,
        allowed_durations_months: [],
        notes: null,
      },
      {
        code: "loss_of_use",
        availability: "bundled_only",
        scope: "vehicle",
        carrier_form_code: "NPCF 20/27",
        carrier_label: "Transportation Replacement (NPCF 20/27)",
        limit_unit: "cad",
        allowed_limits: [2000, 2500, 5000],
        limit_range: null,
        allowed_deductibles: [],
        deductible_range: null,
        allowed_durations_months: [],
        notes: "Bundled only",
      },
      {
        code: "opcf27",
        availability: "bundled_only",
        scope: "vehicle",
        carrier_form_code: "NPCF 20/27",
        carrier_label: null,
        limit_unit: "cad",
        allowed_limits: [75000, 100000],
        limit_range: null,
        allowed_deductibles: [500],
        deductible_range: null,
        allowed_durations_months: [],
        notes: null,
      },
      {
        code: "accident_forgiveness",
        availability: "available",
        scope: "vehicle",
        carrier_form_code: "NPCF ARW",
        carrier_label: "Accident Rating Waiver",
        limit_unit: "cad",
        allowed_limits: [],
        limit_range: null,
        allowed_deductibles: [],
        deductible_range: null,
        allowed_durations_months: [],
        notes: null,
      },
    ],
    bundles: [
      {
        code: "NPCF_20_27",
        carrier_form_code: "NPCF 20/27",
        label: "NPCF 20/27 Bundle",
        bundle_kind: "mandatory_bundle",
        applied_pak_codes: ["PAK6"],
        included_items: [
          { coverage_code: "loss_of_use", allowed_limits: [2000, 2500, 5000] },
          { coverage_code: "opcf27", allowed_limits: [75000, 100000] },
        ],
        notes: "Combined rental & non-owned auto.",
      },
    ],
    ...overrides,
  };
}

const SelectStub = defineComponent({
  name: "Select",
  props: {
    modelValue: { type: [String, Number], default: "" },
    options: {
      type: Array as PropType<Array<{ label: string; value: string }>>,
      default: () => [],
    },
    optionLabel: { type: String, default: "label" },
    optionValue: { type: String, default: "value" },
    ariaLabel: { type: String, default: "" },
  },
  emits: ["update:modelValue"],
  setup(props, { emit }) {
    return () =>
      h(
        "select",
        {
          "aria-label": props.ariaLabel,
          value: props.modelValue,
          onChange: (event: Event) =>
            emit("update:modelValue", (event.target as HTMLSelectElement).value),
        },
        props.options.map((option) =>
          h(
            "option",
            { value: option[props.optionValue as keyof typeof option] },
            option[props.optionLabel as keyof typeof option],
          ),
        ),
      );
  },
});

let wrapper: VueWrapper;

afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
});

async function mountPanel(profile = makeProfile()) {
  mocks.getCatalogue.mockResolvedValue(sampleCatalogue);
  mocks.getForCompany.mockResolvedValue(profile);
  wrapper = mount(AutoCarrierOfferingMatrixPanel, {
    props: { companyId: profile.insurance_company_id },
    global: {
      plugins: [PrimeVue, ConfirmationService],
      stubs: {
        Select: SelectStub,
        MultiSelect: true,
        Dialog: true,
        ConfirmDialog: true,
      },
    },
  });
  await flushPromises();
  return wrapper;
}

describe("AutoCarrierOfferingMatrixPanel", () => {
  it("loads carrier matrix across Core/PD, Endorsements/Protections, and Bundles tabs", async () => {
    await mountPanel();

    expect(mocks.getCatalogue).toHaveBeenCalledOnce();
    expect(mocks.getForCompany).toHaveBeenCalledWith(1);
    expect(wrapper.text()).toContain("Configured");
    expect(wrapper.text()).toContain("Third-Party Liability (BI/PD)");
    expect(wrapper.text()).toContain("$1,000,000, $2,000,000, $5,000,000");

    // Switch to Endorsements & Protections tab
    const tabs = wrapper.findAll('[role="tab"]');
    await tabs[1].trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("Transportation Replacement (NPCF 20/27)");
    expect(wrapper.text()).toContain("Accident Rating Waiver");
    expect(wrapper.text()).toContain("NPCF ARW");

    // Switch to Bundles & Packages tab
    await tabs[2].trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("NPCF 20/27 Bundle");
    expect(wrapper.text()).toContain("Applied PAK6");
  });

  it("saves inline status edits to the backend", async () => {
    const initial = makeProfile();
    const updated = makeProfile({
      offerings: (initial.offerings ?? []).map((item) =>
        item.code === "tpl" ? { ...item, availability: "unavailable" } : item,
      ),
    });
    mocks.saveForCompany.mockResolvedValue(updated);
    await mountPanel(initial);

    const tplSelect = wrapper.find(
      'select[aria-label="Third-Party Liability (BI/PD) offering status"]',
    );
    await tplSelect.setValue("unavailable");
    await flushPromises();

    const saveBtn = wrapper
      .findAllComponents(Button)
      .find((btn) => btn.props("label") === "Save matrix")!;
    expect(saveBtn.attributes("disabled")).toBeUndefined();
    await saveBtn.trigger("click");
    await flushPromises();

    expect(mocks.saveForCompany).toHaveBeenCalledOnce();
    expect(mocks.saveForCompany.mock.calls[0][0]).toBe(1);
    expect(wrapper.text()).toContain("Carrier auto offerings matrix saved.");
  });

  it("loads verified manual preset and handles load failures with retry", async () => {
    const presetProfile = makeProfile();
    mocks.applyPreset.mockResolvedValue(presetProfile);
    await mountPanel(makeProfile({ is_configured: false, bundles: [] }));

    expect(wrapper.text()).toContain("Not configured");
    const presetBtn = wrapper
      .findAllComponents(Button)
      .find((btn) => btn.props("label") === "Apply manual preset")!;
    await presetBtn.trigger("click");
    await flushPromises();

    expect(mocks.applyPreset).toHaveBeenCalledWith(1);
    expect(wrapper.text()).toContain("Configured");

    // Error + Retry flow
    wrapper.unmount();
    mocks.getCatalogue.mockRejectedValueOnce(new Error("boom"));
    mocks.getForCompany.mockRejectedValueOnce(new Error("boom"));
    wrapper = mount(AutoCarrierOfferingMatrixPanel, {
      props: { companyId: 1 },
      global: {
        plugins: [PrimeVue, ConfirmationService],
        stubs: { Select: SelectStub, MultiSelect: true, Dialog: true, ConfirmDialog: true },
      },
    });
    await flushPromises();
    expect(wrapper.text()).toContain("Could not load carrier auto offerings.");

    mocks.getCatalogue.mockResolvedValueOnce(sampleCatalogue);
    mocks.getForCompany.mockResolvedValueOnce(presetProfile);
    const retryBtn = wrapper
      .findAllComponents(Button)
      .find((btn) => btn.props("label") === "Retry")!;
    await retryBtn.trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("Third-Party Liability (BI/PD)");
  });

  it("ignores invalid or NaN companyId transitions during route teardown", async () => {
    await mountPanel();
    expect(mocks.getForCompany).toHaveBeenCalledTimes(1);

    await wrapper.setProps({ companyId: Number.NaN });
    await flushPromises();
    expect(mocks.getForCompany).toHaveBeenCalledTimes(1);
  });
});
