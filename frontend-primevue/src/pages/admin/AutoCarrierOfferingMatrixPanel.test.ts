import { afterEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import { defineComponent, h, type PropType } from "vue";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import fixture from "@/services/__fixtures__/autoCoverageCatalogue.json";
import type { AutoCoverageCatalogue } from "@/modules/policy-rewrite/services/autoCoverageCatalogueApi";
import AutoCarrierOfferingMatrixPanel from "./AutoCarrierOfferingMatrixPanel.vue";

const mocks = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock("@/modules/policy-rewrite/services/autoCoverageCatalogueApi", () => ({
  autoCoverageCatalogueApi: { get: mocks.get },
}));

const catalogue = fixture as AutoCoverageCatalogue;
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
const MultiSelectStub = defineComponent({
  name: "MultiSelect",
  props: {
    modelValue: { type: Array as PropType<number[]>, default: () => [] },
    options: { type: Array as PropType<number[]>, default: () => [] },
    inputId: { type: String, default: "" },
  },
  setup(props) {
    return () =>
      h("div", {
        id: props.inputId,
        "data-options": JSON.stringify(props.options),
        "data-model-value": JSON.stringify(props.modelValue),
      });
  },
});
let wrapper: VueWrapper;

afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
});

async function open() {
  mocks.get.mockResolvedValue(catalogue);
  wrapper = mount(AutoCarrierOfferingMatrixPanel, {
    props: { companyId: 7 },
    global: {
      plugins: [PrimeVue],
      stubs: { Select: SelectStub, MultiSelect: MultiSelectStub },
    },
  });
  await flushPromises();
  return wrapper;
}

function offeringSelect(label: string) {
  return wrapper.find(`select[aria-label="${label} offering status"]`);
}

describe("insurer Auto offerings prototype", () => {
  it("lists only endorsements and protections, initially unverified", async () => {
    await open();
    const listed = catalogue.coverages.filter(
      (row) => row.group === "endorsement" || row.group === "protection",
    );
    const omitted = catalogue.coverages.filter(
      (row) => row.group === "core" || row.group === "physical_damage",
    );

    expect(mocks.get).toHaveBeenCalledOnce();
    for (const row of listed) {
      expect(wrapper.text()).toContain(row.label);
      expect((offeringSelect(row.label).element as HTMLSelectElement).value).toBe("unverified");
    }
    for (const row of omitted) expect(wrapper.text()).not.toContain(row.label);
    expect(wrapper.text()).toContain(`${listed.length} unverified`);
  });

  it("shows carrier option choices when available and filters by status", async () => {
    await open();
    const offering = catalogue.coverages.find(
      (row) =>
        row.group === "endorsement" &&
        (row.limit_presets.length ||
          row.deductible_presets.length ||
          row.duration_month_presets.length),
    )!;

    await offeringSelect(offering.label).setValue("available");
    await flushPromises();

    expect(wrapper.text()).toContain("Available");
    expect(wrapper.text()).toContain("Leave a field empty to allow every catalogue option.");
    const optionSelectors = wrapper.findAll("[data-options]");
    for (const selector of optionSelectors) {
      expect(selector.attributes("data-model-value")).toBe("[]");
    }
    expect(
      optionSelectors.map((selector) => JSON.parse(selector.attributes("data-options")!)),
    ).toContainEqual(
      offering.limit_presets.length
        ? offering.limit_presets
        : offering.deductible_presets.length
          ? offering.deductible_presets
          : offering.duration_month_presets,
    );

    await wrapper.find('select[aria-label="Filter by offering status"]').setValue("available");
    await flushPromises();

    expect(wrapper.findAll(".p-datatable-tbody > tr")).toHaveLength(1);
    expect(wrapper.text()).toContain("1 available");
    expect(mocks.get).toHaveBeenCalledOnce();
  });

  it("resets prototype state and exposes catalogue failures with an explicit retry", async () => {
    await open();
    const offering = catalogue.coverages.find((row) => row.group === "endorsement")!;
    await offeringSelect(offering.label).setValue("unavailable");
    await flushPromises();
    await wrapper.findComponent(Button).trigger("click");
    await flushPromises();
    expect((offeringSelect(offering.label).element as HTMLSelectElement).value).toBe("unverified");

    wrapper.unmount();
    mocks.get.mockReset();
    mocks.get.mockRejectedValueOnce(new Error("network"));
    wrapper = mount(AutoCarrierOfferingMatrixPanel, {
      props: { companyId: 7 },
      global: {
        plugins: [PrimeVue],
        stubs: { Select: SelectStub, MultiSelect: MultiSelectStub },
      },
    });
    await flushPromises();

    expect(wrapper.text()).toContain("Could not load the shared coverage definitions.");
    expect(wrapper.text()).toContain("Retry");
    expect(mocks.get).toHaveBeenCalledOnce();
    mocks.get.mockResolvedValueOnce(catalogue);
    await wrapper
      .findAllComponents(Button)
      .find((button) => button.props("label") === "Retry")!
      .trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain(
      catalogue.coverages.find((row) => row.group === "endorsement" || row.group === "protection")!
        .label,
    );
    expect(mocks.get).toHaveBeenCalledTimes(2);
  });
});
