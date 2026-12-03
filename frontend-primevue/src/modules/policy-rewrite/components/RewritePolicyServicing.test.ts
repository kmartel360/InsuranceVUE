import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import type { RewriteCorrectionContext } from "@/services/policyRewriteApi";
import RewritePolicyServicing from "./RewritePolicyServicing.vue";

const mocks = vi.hoisted(() => ({ context: vi.fn(), edit: vi.fn(), number: vi.fn() }));
vi.mock("@/services/policyRewriteApi", () => ({
  policyRewriteApi: {
    correctionContext: mocks.context,
    editTransaction: mocks.edit,
    editPolicyNumber: mocks.number,
  },
}));

function context(): RewriteCorrectionContext {
  const source: RewriteCorrectionContext["transactions"][number] = {
    id: 8,
    ledger: "lifecycle",
    transaction_type: "XLC",
    effective_date: "2026-09-01",
    premium: "-100.01",
    statement_month: "2026-09",
    status: "confirmed",
    agreement_snapshot: {
      company: { id: 1, name: "Insurer", rate: "0.125", label: null },
      line_of_business: { id: 1, name: "Auto" },
      brokerage: { id: 1, agreement_id: 1, percentage: "10" },
      branch: { id: 1, percentage: "25" },
      agent: { id: 1, agreement_id: 1, percentage: "65", allow_chargeback: true },
      transaction_type: "NBS",
      effective_date: "2026-01-01",
    },
    gross_commission: "-12.50",
    brokerage_amount: "-1.25",
    branch_amount: "-3.12",
    agent_amount: "-8.13",
    reconciled: true,
    reconciled_at: "2026-10-01T10:00:00",
    reconciled_by: 1,
    source: null,
  };
  return {
    version: 4,
    policy_number: "BINDER-001",
    transactions: [
      source,
      {
        ...source,
        id: 9,
        transaction_type: "XLC_REV",
        premium: "100.01",
        statement_month: "2026-10",
        source: { ledger: "lifecycle", id: 8 },
      },
    ],
    draft_renewals: [
      { id: 21, version: 2, policy_number: "BINDER-001", start_date: "2027-01-01" },
      { id: 22, version: 3, policy_number: "BINDER-001", start_date: "2027-01-01" },
    ],
    insurer_agreements: [
      {
        id: 1,
        insurance_company_id: 10,
        insurance_company_name: "Insurer",
        line_of_business_id: 1,
        label: "Standard",
        commission_rate: "0.125",
        transaction_types: "NBS,RWL",
        effective_date: "2025-01-01",
        end_date: null,
      },
      {
        id: 2,
        insurance_company_id: 10,
        insurance_company_name: "Insurer",
        line_of_business_id: 1,
        label: "Preferred",
        commission_rate: "0.15",
        transaction_types: "NBS,RWL",
        effective_date: "2025-01-01",
        end_date: null,
      },
    ],
  };
}
let wrapper: VueWrapper;
beforeEach(() => {
  vi.resetAllMocks();
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date("2026-11-18T17:00:00Z"));
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  mocks.context.mockResolvedValue(context());
  mocks.edit.mockResolvedValue({ version: 5 });
  mocks.number.mockResolvedValue({ version: 5 });
});
afterEach(() => {
  wrapper?.unmount();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});
function mountEditor(transaction?: { ledger: "policy" | "lifecycle"; id: number }) {
  wrapper = mount(RewritePolicyServicing, {
    props: {
      customerCode: "123456",
      quoteId: 7,
      version: 4,
      ...(transaction ? { transaction } : {}),
    },
    global: { plugins: [PrimeVue], stubs: { teleport: true } },
  });
}
async function open(label: string) {
  await wrapper.get(`[aria-label="${label}"]`).trigger("click");
  await flushPromises();
}
async function submit() {
  await wrapper.get("form").trigger("submit");
  await flushPromises();
}
function setAmount(inputId: string, value: number) {
  const shortKey = inputId.replace(/^correction-/, "");
  const input = wrapper.findAllComponents(InputNumber).find((component) => {
    const props = component.props() as { inputId?: string };
    return (
      props.inputId === inputId ||
      props.inputId?.endsWith(`-${inputId}`) ||
      props.inputId?.endsWith(`-${shortKey}`)
    );
  });
  if (!input) throw new Error(`Missing amount input ${inputId}`);
  input.vm.$emit("update:modelValue", value);
}

function setAgreement(agreementId: number) {
  const select = wrapper.findAllComponents(Select).find((component) => {
    const props = component.props() as { inputId?: string };
    return (
      props.inputId === "correction-agreement" ||
      props.inputId?.endsWith("-agreement")
    );
  });
  if (!select) throw new Error("Missing insurer agreement select");
  select.vm.$emit("update:modelValue", agreementId);
}

it("edits a statement month in place, requiring an explicit reconciliation warning acknowledgement", async () => {
  mountEditor({ ledger: "lifecycle", id: 8 });
  await open("Edit transaction");
  expect(wrapper.find('[id$="-rate"]').exists()).toBe(false);
  expect(wrapper.find('[id$="-brokerage"]').exists()).toBe(false);
  expect(wrapper.find('[id$="-agent"]').exists()).toBe(false);
  expect(wrapper.text()).toContain("12.5%");
  expect(wrapper.text()).toContain("10%");
  expect(wrapper.text()).toContain("25%");
  expect(wrapper.text()).toContain("65%");
  await wrapper.get('[id$="-month"]').setValue("2026-10");
  await wrapper.get('[id$="-reason"]').setValue("Processed on October statement");
  await submit();
  expect(mocks.edit).not.toHaveBeenCalled();
  expect(wrapper.text()).toContain("clears reconciliation on 1 transaction");
  expect(wrapper.text()).not.toContain("linked inverse transaction(s) will receive");
  await wrapper.get('input[type="checkbox"]').setValue(true);
  await submit();
  expect(mocks.edit).toHaveBeenCalledExactlyOnceWith("123456", 7, "lifecycle", 8, {
    version: 4,
    premium: -100.01,
    statement_month: "2026-10",
    commission_agreement_id: 1,
    reason: "Processed on October statement",
    clear_reconciliation: true,
  });
  expect(wrapper.emitted("saved")).toHaveLength(1);
});

it("locks inverse amounts, navigates to the original and switches insurer agreement instead of freehand rates", async () => {
  mountEditor({ ledger: "lifecycle", id: 9 });
  await open("Edit transaction");
  expect(wrapper.get('[id$="-premium"]').attributes("disabled")).toBeDefined();
  const original = wrapper.findAll("button").find((button) => button.text() === "Edit original");
  await original!.trigger("click");
  setAmount("correction-premium", -200.01);
  setAgreement(2);
  await flushPromises();
  expect(wrapper.text()).toContain("15%");
  expect(wrapper.text()).toContain("1 linked inverse transaction");
  expect(wrapper.text()).toContain("clears reconciliation on 2 transaction");
  await wrapper.get('[id$="-reason"]').setValue("Correct insurer premium and agreement");
  await wrapper.get('input[type="checkbox"]').setValue(true);
  await submit();
  expect(mocks.edit).toHaveBeenCalledExactlyOnceWith(
    "123456",
    7,
    "lifecycle",
    8,
    expect.objectContaining({
      premium: -200.01,
      commission_agreement_id: 2,
      clear_reconciliation: true,
      statement_month: "2026-09",
    }),
  );
});

it("replaces a binder number and includes only explicitly selected draft renewal versions", async () => {
  mountEditor();
  await open("Edit policy number");
  await wrapper.get('[id$="-policy-number"]').setValue(" FINAL-123 ");
  await wrapper.get('[id$="-reason"]').setValue("Final insurer documents received");
  await wrapper.findAll('input[type="checkbox"]')[0]!.setValue(true);
  await submit();
  expect(mocks.number).toHaveBeenCalledExactlyOnceWith("123456", 7, {
    version: 4,
    policy_number: "FINAL-123",
    reason: "Final insurer documents received",
    draft_renewals: [{ id: 21, version: 2 }],
  });
  expect(wrapper.emitted("saved")).toHaveLength(1);
});

it("retains inputs on a conflict and never retries automatically", async () => {
  mocks.edit.mockRejectedValue({
    response: { status: 409, data: { message: "Version conflict" } },
  });
  mountEditor({ ledger: "lifecycle", id: 8 });
  await open("Edit transaction");
  await wrapper.get('[id$="-month"]').setValue("2026-10");
  await wrapper.get('[id$="-reason"]').setValue("Keep this reason");
  await wrapper.get('input[type="checkbox"]').setValue(true);
  await submit();
  expect(wrapper.text()).toContain("Version conflict");
  expect((wrapper.get('[id$="-reason"]').element as HTMLTextAreaElement).value).toBe(
    "Keep this reason",
  );
  expect((wrapper.get('[id$="-month"]').element as HTMLInputElement).value).toBe("2026-10");
  await submit();
  expect(mocks.edit).toHaveBeenCalledTimes(1);
  expect(wrapper.emitted("saved")).toBeUndefined();
});

it("keeps a corrected pending transaction pending without a statement month", async () => {
  const loaded = context();
  loaded.transactions[0] = {
    ...loaded.transactions[0]!,
    status: "pending",
    statement_month: null,
    reconciled: false,
  };
  loaded.transactions = loaded.transactions.slice(0, 1);
  mocks.context.mockResolvedValue(loaded);
  mountEditor({ ledger: "lifecycle", id: 8 });
  await open("Edit transaction");
  expect(wrapper.find('[id$="-month"]').exists()).toBe(false);
  setAmount("correction-premium", -200);
  await wrapper.get('[id$="-reason"]').setValue("Actual insurer amount");
  await submit();
  expect(mocks.edit).toHaveBeenCalledWith(
    "123456",
    7,
    "lifecycle",
    8,
    expect.objectContaining({
      premium: -200,
      statement_month: null,
    }),
  );
});

it("blocks editing when the loaded correction context is stale", async () => {
  mocks.context.mockResolvedValue({ ...context(), version: 5 });
  mountEditor();
  await open("Edit policy number");
  expect(wrapper.text()).toContain("Close and reload the policy");
  expect(wrapper.find("form").exists()).toBe(false);
  expect(mocks.number).not.toHaveBeenCalled();
});

it("preserves the saved insurer agreement id for a month-only correction", async () => {
  const loaded = context();
  loaded.transactions[0]!.agreement_snapshot.company.id = 99;
  loaded.transactions[0]!.agreement_snapshot.company.rate = "0.123456789012345";
  mocks.context.mockResolvedValue(loaded);
  mountEditor({ ledger: "lifecycle", id: 8 });
  await open("Edit transaction");
  await wrapper.get('[id$="-month"]').setValue("2026-10");
  await wrapper.get('[id$="-reason"]').setValue("Statement timing only");
  await wrapper.get('input[type="checkbox"]').setValue(true);
  await submit();
  expect(mocks.edit).toHaveBeenCalledWith(
    "123456",
    7,
    "lifecycle",
    8,
    expect.objectContaining({ commission_agreement_id: 99 }),
  );
});
