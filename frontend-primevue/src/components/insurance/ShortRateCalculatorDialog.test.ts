import { afterEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import { defineComponent } from "vue";
import PrimeVue from "primevue/config";
import ShortRateCalculatorDialog, {
  type ShortRatePolicyContext,
} from "./ShortRateCalculatorDialog.vue";

const mocks = vi.hoisted(() => ({
  getShortRateTables: vi.fn(),
  calculateShortRate: vi.fn(),
  listCompanies: vi.fn(),
  listLobs: vi.fn(),
  toastAdd: vi.fn(),
}));

vi.mock("@/services/shortRateApi", () => ({
  getShortRateTables: mocks.getShortRateTables,
  calculateShortRate: mocks.calculateShortRate,
}));
vi.mock("@/services/insuranceCompaniesApi", () => ({
  insuranceCompaniesApi: { list: mocks.listCompanies },
}));
vi.mock("@/services/organizationsApi", () => ({
  lobApi: { list: mocks.listLobs },
}));
vi.mock("primevue/usetoast", () => ({
  useToast: () => ({ add: mocks.toastAdd }),
}));

let wrapper: VueWrapper | undefined;

afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
});

const DialogStub = defineComponent({
  props: ["visible", "header"],
  emits: ["update:visible", "hide"],
  template: '<div v-if="visible" data-testid="dialog"><slot /><slot name="footer" /></div>',
});

const SelectStub = defineComponent({
  props: ["modelValue", "options", "placeholder"],
  emits: ["update:modelValue", "change", "clear"],
  template: '<div class="select-stub" :data-value="modelValue" />',
});

const InputNumberStub = defineComponent({
  props: ["modelValue", "placeholder"],
  emits: ["update:modelValue"],
  template: '<input class="input-number-stub" :placeholder="placeholder" :value="modelValue ?? \'\'" />',
});

const DatePickerStub = defineComponent({
  props: ["modelValue", "placeholder", "minDate", "maxDate"],
  emits: ["update:modelValue"],
  template: '<input class="datepicker-stub" :placeholder="placeholder" />',
});

function mountDialog(props: {
  modelValue?: boolean;
  initialPolicy?: ShortRatePolicyContext | null;
  policies?: ShortRatePolicyContext[];
}) {
  mocks.listCompanies.mockResolvedValue([{ id: 10, name: "Aviva Canada" }]);
  mocks.listLobs.mockResolvedValue([{ id: 2, name: "Personal Auto", is_active: true }]);
  return mount(ShortRateCalculatorDialog, {
    props: {
      modelValue: props.modelValue ?? false,
      initialPolicy: props.initialPolicy ?? null,
      policies: props.policies,
    },
    global: {
      plugins: [PrimeVue],
      stubs: {
        Dialog: DialogStub,
        Select: SelectStub,
        InputNumber: InputNumberStub,
        DatePicker: DatePickerStub,
      },
    },
  });
}

it("pre-fills policy details, auto-selects the matching LOB table, and calculates settlement against amount paid", async () => {
  mocks.getShortRateTables.mockResolvedValue([
    {
      id: 100,
      insurance_company_id: 10,
      line_of_business_id: null,
      name: "Aviva All-LOB Default",
      table_type: "lookup",
      tiers: [{ day_from: 1, day_to: 365, retained_pct: 40 }],
      is_active: true,
    },
    {
      id: 101,
      insurance_company_id: 10,
      line_of_business_id: 2,
      name: "Aviva Auto Short Rate",
      table_type: "lookup",
      tiers: [{ day_from: 1, day_to: 365, retained_pct: 37.5 }],
      is_active: true,
    },
  ]);

  mocks.calculateShortRate.mockResolvedValue({
    table_id: 101,
    table_name: "Aviva Auto Short Rate",
    table_type: "lookup",
    days_in_force: 100,
    term_days: 365,
    annual_premium: "2400.00",
    tier: { day_from: 1, day_to: 365, retained_pct: 37.5 },
    retained_pct: "37.5",
    retained_amount: "900.00",
    refund_amount: "1500.00",
    pro_rata_earned: null,
    penalty_pct: null,
    penalty_amount: null,
    amount_paid: "600.00",
    balance_due: "300.00",
    net_refund_amount: "0.00",
  });

  const policy: ShortRatePolicyContext = {
    id: 42,
    policy_number: "AVV-42",
    insurance_company_id: 10,
    insurance_company_name: "Aviva Canada",
    line_of_business_id: 2,
    line_of_business_name: "Personal Auto",
    start_date: "2026-01-01",
    expiry_date: "2027-01-01",
    premium: 2200,
    financial_summary: {
      premium_complete: true,
      net_term_premium: 2400,
    },
  };

  wrapper = mountDialog({ modelValue: false, initialPolicy: policy });
  await wrapper.setProps({ modelValue: true });
  await flushPromises();

  // Policy banner shows actual policy details
  expect(wrapper.find('[data-testid="short-rate-policy-banner"]').text()).toContain("AVV-42");
  expect(wrapper.find('[data-testid="short-rate-policy-banner"]').text()).toContain("Aviva Canada");
  expect(wrapper.find('[data-testid="short-rate-policy-banner"]').text()).toContain("2026-01-01");
  expect(wrapper.find('[data-testid="short-rate-policy-banner"]').text()).toContain("2027-01-01");

  // Queries short-rate tables for the policy's insurer + LOB and auto-selects exact LOB match (101)
  expect(mocks.getShortRateTables).toHaveBeenCalledWith({
    insurance_company_id: 10,
    line_of_business_id: 2,
  });

  // Set cancellation date and optional amount_paid (600 < 900 short rate owed)
  const datePickers = wrapper.findAllComponents(DatePickerStub);
  expect(datePickers).toHaveLength(3);
  datePickers[2]!.vm.$emit("update:modelValue", new Date("2026-04-11T00:00:00"));

  const inputNumbers = wrapper.findAllComponents(InputNumberStub);
  expect(inputNumbers).toHaveLength(2);
  expect(inputNumbers[0]!.props("modelValue")).toBe(2400);
  inputNumbers[1]!.vm.$emit("update:modelValue", 600);
  await flushPromises();

  // Click Calculate
  const calcBtn = wrapper.findAll("button").find((b) => b.text().includes("Calculate"))!;
  await calcBtn.trigger("click");
  await flushPromises();

  expect(mocks.calculateShortRate).toHaveBeenCalledWith({
    table_id: 101,
    annual_premium: "2400.00",
    start_date: "2026-01-01",
    expiry_date: "2027-01-01",
    cancellation_date: "2026-04-11",
    amount_paid: "600.00",
  });

  // Shows Balance Still Owed ($300.00)
  const settlement = wrapper.find('[data-testid="short-rate-paid-settlement"]');
  expect(settlement.exists()).toBe(true);
  expect(settlement.text()).toContain("Balance Still Owed by Insured");
  expect(settlement.text()).toContain("$300.00");

  // Live update: if insured paid $1,400, immediately flips to Net Refund Due ($500.00)
  inputNumbers[1]!.vm.$emit("update:modelValue", 1400);
  await flushPromises();
  expect(wrapper.find('[data-testid="short-rate-paid-settlement"]').text()).toContain(
    "Net Refund Due to Insured",
  );
  expect(wrapper.find('[data-testid="short-rate-paid-settlement"]').text()).toContain("$500.00");

  // Clearing amount_paid hides the settlement card instead of sticking on stale backend amount_paid
  inputNumbers[1]!.vm.$emit("update:modelValue", null);
  await flushPromises();
  expect(wrapper.find('[data-testid="short-rate-paid-settlement"]').exists()).toBe(false);

  // Changing a calculation input (e.g. policy premium) clears the stale calculation result
  inputNumbers[0]!.vm.$emit("update:modelValue", 3000);
  await flushPromises();
  expect(wrapper.find('[data-testid="short-rate-results"]').exists()).toBe(false);
});

it("omits amount_paid settlement when amount_paid is left blank", async () => {
  mocks.getShortRateTables.mockResolvedValue([
    {
      id: 100,
      insurance_company_id: 10,
      line_of_business_id: null,
      name: "Aviva Default",
      table_type: "lookup",
      tiers: [{ day_from: 1, day_to: 365, retained_pct: 25 }],
      is_active: true,
    },
  ]);

  mocks.calculateShortRate.mockResolvedValue({
    table_id: 100,
    table_name: "Aviva Default",
    table_type: "lookup",
    days_in_force: 60,
    term_days: 365,
    annual_premium: "1000.00",
    tier: { day_from: 1, day_to: 365, retained_pct: 25 },
    retained_pct: "25",
    retained_amount: "250.00",
    refund_amount: "750.00",
    pro_rata_earned: null,
    penalty_pct: null,
    penalty_amount: null,
    amount_paid: null,
    balance_due: null,
    net_refund_amount: null,
  });

  const policy: ShortRatePolicyContext = {
    id: 7,
    policy_number: "AVV-7",
    insurance_company_id: 10,
    line_of_business_id: 2,
    start_date: "2026-01-01",
    expiry_date: "2027-01-01",
    premium: 1000,
  };

  wrapper = mountDialog({ modelValue: false, initialPolicy: policy });
  await wrapper.setProps({ modelValue: true });
  await flushPromises();

  const datePickers = wrapper.findAllComponents(DatePickerStub);
  datePickers[2]!.vm.$emit("update:modelValue", new Date("2026-03-02T00:00:00"));
  await flushPromises();

  const calcBtn = wrapper.findAll("button").find((b) => b.text().includes("Calculate"))!;
  await calcBtn.trigger("click");
  await flushPromises();

  expect(mocks.calculateShortRate).toHaveBeenCalledWith({
    table_id: 100,
    annual_premium: "1000.00",
    start_date: "2026-01-01",
    expiry_date: "2027-01-01",
    cancellation_date: "2026-03-02",
    amount_paid: null,
  });

  expect(wrapper.find('[data-testid="short-rate-results"]').exists()).toBe(true);
  expect(wrapper.find('[data-testid="short-rate-paid-settlement"]').exists()).toBe(false);
});
