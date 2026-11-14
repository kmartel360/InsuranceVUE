import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Select from "primevue/select";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Textarea from "primevue/textarea";
import Button from "primevue/button";
import { policyRewriteApi, type RewriteAutoApplicationRemarks } from "@/services/policyRewriteApi";
import Remarks from "./RewriteAutoApplicationRemarks.vue";

const mocks = vi.hoisted(() => ({ toast: vi.fn(), download: vi.fn() }));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toast }) }));
vi.mock("@/utils/native", () => ({ downloadNative: mocks.download }));
const vehicles = ["one", "two"].map((key) => ({
  vehicle_key: key,
  year: 2026,
  make: "Example",
  model: key,
  coverages: [{ coverage_code: "collision", state: "excluded" as const }],
}));
let wrapper: VueWrapper;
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
  vi.restoreAllMocks();
  vi.clearAllMocks();
  vi.unstubAllGlobals();
});
function open(modelValue: RewriteAutoApplicationRemarks = {}, readonly = false) {
  wrapper = mount(Remarks, {
    props: {
      modelValue,
      vehicles,
      customerCode: "100001",
      quoteId: 9,
      printSource: { revision_id: 7 },
      readonly,
    },
    global: { plugins: [PrimeVue] },
  });
}
function latest(): RewriteAutoApplicationRemarks {
  const events = wrapper.emitted<[RewriteAutoApplicationRemarks]>("update:modelValue")!;
  return events[events.length - 1]![0];
}
function decision(vehicle: string, coverage: string) {
  return wrapper
    .findAllComponents(Select)
    .find((select) =>
      (select.props() as { inputId: string }).inputId.endsWith(`-${vehicle}-${coverage}`),
    )!;
}

it("keeps coverage discussion unanswered and independent per vehicle without changing exclusions", async () => {
  const original: RewriteAutoApplicationRemarks = {};
  open(original);
  expect((decision("one", "collision").props() as { modelValue: unknown }).modelValue).toBeNull();
  decision("one", "collision").vm.$emit("update:modelValue", "declined");
  await wrapper.setProps({ modelValue: latest() });
  decision("two", "collision").vm.$emit("update:modelValue", "does_not_qualify");
  await wrapper.setProps({ modelValue: latest() });
  decision("one", "telematics").vm.$emit("update:modelValue", "accepted");
  expect(latest().vehicle_records).toEqual([
    { vehicle_key: "one", coverage_discussions: { collision: "declined", telematics: "accepted" } },
    { vehicle_key: "two", coverage_discussions: { collision: "does_not_qualify" } },
  ]);
  expect(original).toEqual({});
  expect(vehicles.map((vehicle) => vehicle.coverages[0]?.state)).toEqual(["excluded", "excluded"]);
});

it("records other operators without converting licence numbers or deleting details on not applicable", async () => {
  open({ autoplus_operators: [{}] });
  const licence = wrapper
    .findAllComponents(InputText)
    .find((input) => input.attributes("id")?.endsWith("-autoplus_operators-0-licence_number"))!;
  licence.vm.$emit("update:modelValue", "0012345");
  await wrapper.setProps({ modelValue: latest() });
  const status = wrapper
    .findAllComponents(Select)
    .find((select) =>
      (select.props() as { inputId: string }).inputId.endsWith("-autoplus_other_operators"),
    )!;
  status.vm.$emit("update:modelValue", "not_applicable");
  expect(latest().autoplus_operators?.[0]?.licence_number).toBe("0012345");
});

it("reads use and percentage from vehicle data without updating saved remarks", async () => {
  open({ vehicle_records: [{ vehicle_key: "one", business_percentage: 90 }] });
  await wrapper.setProps({
    vehicles: [{ ...vehicles[0]!, use_code: "business", business_pct: "25.50" }],
  });
  const use = wrapper
    .findAllComponents(InputText)
    .find((input) => input.attributes("id")?.endsWith("-one-recorded-use"))!;
  const percentage = wrapper.findComponent(InputNumber);
  expect((use.props() as { modelValue: string }).modelValue).toBe("Business");
  expect((percentage.props() as { modelValue: number; readonly: boolean }).modelValue).toBe(25.5);
  expect((percentage.props() as { readonly: boolean }).readonly).toBe(true);
  percentage.vm.$emit("update:modelValue", 80);
  use.vm.$emit("update:modelValue", "Farm");
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
  await wrapper.setProps({
    vehicles: [{ ...vehicles[0]!, use_code: "commute", business_pct: 0 }],
  });
  expect((use.props() as { modelValue: string }).modelValue).toBe("Commute");
  expect((percentage.props() as { modelValue: number }).modelValue).toBe(0);
});

it("shows recorded lapse history without answering or populating non-payment remarks", async () => {
  open();
  await wrapper.setProps({
    drivers: [
      {
        member_id: 2,
        member_snapshot: {
          first_name: "Jane",
          last_name: "Example",
          company_name: null,
          date_of_birth: null,
        },
        lapses: [
          {
            date: "2025-01-01",
            duration_months: 2,
            description: "Recorded lapse for review",
            reinstate_date: "2025-03-01",
          },
        ],
      },
    ],
  });
  expect(wrapper.text()).toContain("Jane Example");
  expect(wrapper.text()).toContain("Recorded lapse for review");
  expect(wrapper.text()).toContain("Duration: 2 months");
  const status = wrapper
    .findAllComponents(Select)
    .find((select) =>
      (select.props() as { inputId: string }).inputId.endsWith("-non_payment_history"),
    )!;
  expect((status.props() as { modelValue: unknown }).modelValue).toBeNull();
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
});

it("locks controls and guards emitted edits in a historical snapshot", () => {
  open({ autoplus_operators: [{}] }, true);
  expect(
    wrapper
      .findAll("input,textarea")
      .every(
        (input) =>
          (input.element as HTMLInputElement).disabled ||
          (input.element as HTMLInputElement).readOnly,
      ),
  ).toBe(true);
  for (const input of wrapper.findAllComponents(Select))
    input.vm.$emit("update:modelValue", "declined");
  for (const input of wrapper.findAllComponents(InputText))
    input.vm.$emit("update:modelValue", "Edited");
  for (const input of wrapper.findAllComponents(Textarea))
    input.vm.$emit("update:modelValue", "Edited");
  for (const input of wrapper.findAllComponents(InputNumber))
    input.vm.$emit("update:modelValue", 75);
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
});

it("downloads one PDF from the exact source and surfaces printing failures", async () => {
  const blob = new Blob(["PDF"], { type: "application/pdf" });
  const download = vi.spyOn(policyRewriteApi, "downloadAutoRemarks").mockResolvedValue(blob);
  mocks.download.mockResolvedValue(null);
  open();
  const button = wrapper
    .findAllComponents(Button)
    .find((item) => (item.props() as { label: string }).label === "Print Application Remarks")!;
  button.vm.$emit("click");
  await flushPromises();
  expect(download).toHaveBeenCalledWith("100001", 9, { revision_id: 7 });
  expect(mocks.download).toHaveBeenCalledWith("Auto Application Remarks - Quote 9.pdf", blob);
  await wrapper.setProps({ printDisabled: true });
  button.vm.$emit("click");
  await flushPromises();
  expect(download).toHaveBeenCalledTimes(1);
  await wrapper.setProps({ printDisabled: false });
  download.mockRejectedValueOnce(new Error("Printing unavailable"));
  button.vm.$emit("click");
  await flushPromises();
  expect(mocks.toast).toHaveBeenCalledWith(
    expect.objectContaining({ severity: "error", detail: "Printing unavailable" }),
  );
});
