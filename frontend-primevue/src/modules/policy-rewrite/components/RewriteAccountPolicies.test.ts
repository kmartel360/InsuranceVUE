import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import { defineComponent } from "vue";
import PrimeVue from "primevue/config";
import DataTable from "primevue/datatable";
import Menu from "primevue/menu";
import Select from "primevue/select";
import InputNumber from "primevue/inputnumber";
import Checkbox from "primevue/checkbox";
import RewriteAccountPolicies from "./RewriteAccountPolicies.vue";
import RewritePolicyActionDialog from "./RewritePolicyActionDialog.vue";
import RewriteDocumentActions from "./RewriteDocumentActions.vue";
import type {
  PolicyRewriteQuote,
  RewriteCancellationHistory,
  PolicyRewriteChanges,
} from "@/services/policyRewriteApi";
import type { TransactionRow } from "../services/policyPresentation";
import { autoTermEnd, personalAutoTerm, termEnd } from "../services/autoTerms";

const mocks = vi.hoisted(() => ({
  push: vi.fn(),
  get: vi.fn(),
  changes: vi.fn(),
  history: vi.fn(),
  preview: vi.fn(),
  cancel: vi.fn(),
  restore: vi.fn(),
  options: vi.fn(),
  prepare: vi.fn(),
  renew: vi.fn(),
  review: vi.fn(),
  issue: vi.fn(),
  finalize: vi.fn(),
  finalizeChange: vi.fn(),
  finalizeLifecycle: vi.fn(),
  adjustLifecycle: vi.fn(),
}));
vi.mock("vue-router", () => ({ useRouter: () => ({ push: mocks.push }) }));
vi.mock("@/stores/tabs", () => ({ useTabStore: () => ({ pendingNewTab: false }) }));
vi.mock("@/services/policyRewriteApi", () => ({
  policyRewriteApi: {
    getQuote: mocks.get,
    listChanges: mocks.changes,
    listAutoCancellations: mocks.history,
    previewAutoCancellation: mocks.preview,
    cancelAutoPolicy: mocks.cancel,
    restoreAutoCancellation: mocks.restore,
    renewalOptions: mocks.options,
    createRenewal: mocks.prepare,
    issueRenewal: mocks.renew,
    reviewAutoQuote: mocks.review,
    issueAutoQuote: mocks.issue,
    finalizeAutoFinancials: mocks.finalize,
    finalizeAutoChangeTransaction: mocks.finalizeChange,
    finalizeAutoLifecycleTransaction: mocks.finalizeLifecycle,
    adjustAutoLifecycleTransaction: mocks.adjustLifecycle,
  },
}));
function policy(): PolicyRewriteQuote {
  return {
    id: 9,
    version: 4,
    client_customer_code: "123456",
    status: "issued",
    recorded_status: "issued",
    coverage_type: "auto",
    term_state: "future",
    in_force: false,
    policy_number: "RW-TEST",
    insurance_company_id: 1,
    insurance_company_name: "Saved Insurer",
    line_of_business_id: 2,
    line_of_business_name: "Personal Auto",
    commission_agreement_id: 1,
    brokerage_branch_agreement_id: 2,
    user_commission_agreement_id: 3,
    brokerage_id: 1,
    branch_id: 2,
    writing_user_id: 3,
    start_date: "2027-01-01",
    expiry_date: "2028-01-01",
    premium: 1000.01,
    statement_month: null,
    named_insureds: [],
    contract_data: { vehicles: [], drivers: [] },
    commission_basis: {
      company: { id: 1, name: "Saved Insurer", rate: ".15", label: "RWL 15%" },
      line_of_business: { id: 2, name: "Auto" },
      brokerage: { agreement_id: 2, id: 1, percentage: "10" },
      branch: { id: 2, percentage: "25" },
      agent: { agreement_id: 3, id: 3, percentage: "65", allow_chargeback: false },
      transaction_type: "NBS",
      effective_date: "2027-01-01",
    },
    notes: null,
    issued_at: "2026-12-01T12:00:00Z",
    created_at: null,
    updated_at: null,
    transaction: {
      id: 1,
      transaction_type: "NBS",
      effective_date: "2027-01-01",
      premium: 1000.01,
      statement_month: null,
      status: "pending",
      gross_commission: null,
      brokerage_amount: null,
      branch_amount: null,
      agent_amount: null,
    },
  };
}
function history(): RewriteCancellationHistory {
  return {
    quote_id: 9,
    version: 4,
    recorded_status: "issued",
    term_state: "future",
    in_force: false,
    net_term_premium: 1000.01,
    premium_complete: true,
    pending_transactions: 1,
    cancellations: [],
    transactions: [],
  };
}
function changes(): PolicyRewriteChanges {
  const p = policy();
  const snapshot = {
    quote_id: p.id,
    policy_number: p.policy_number,
    insurance_company_id: 1,
    line_of_business_id: 2,
    start_date: p.start_date,
    expiry_date: p.expiry_date,
    premium: "1000.01",
    statement_month: null,
    named_insureds: [],
    contract_data: p.contract_data,
    policy_information: {},
    commission_basis: p.commission_basis,
  };
  return {
    quote_id: 9,
    version: 4,
    latest_change_id: null,
    latest_contract: snapshot,
    opening_contract: snapshot,
    applicable_contract: snapshot,
    as_of: "2026-12-01",
    net_term_premium: 1000.01,
    premium_complete: true,
    changes: [],
  };
}
let wrapper: VueWrapper;
beforeEach(() => {
  vi.resetAllMocks();
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date("2026-12-01T17:00:00Z"));
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  mocks.get.mockResolvedValue(policy());
  mocks.changes.mockResolvedValue(changes());
  mocks.history.mockResolvedValue(history());
  mocks.preview.mockResolvedValue({
    version: 4,
    effective_at: "2027-01-01T00:01",
    affected_change_ids: [7, 5],
    financial_impacts: [],
    premium: -1000.01,
    opening_transaction: { ...policy().transaction, transaction_type: "RWL" },
  });
});
afterEach(() => {
  wrapper?.unmount();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});
function list(policies = [policy()]) {
  wrapper = mount(RewriteAccountPolicies, {
    props: { policies, customerCode: "123456", loading: false, error: "" },
    global: { plugins: [PrimeVue], stubs: { RewritePolicyActionDialog: true } },
  });
  return wrapper;
}
function dialog(
  action: "renew" | "cancel" | "renewal-cancel" | "restore" | "finance" | "adjust",
  p = policy(),
  target?: TransactionRow,
) {
  wrapper = mount(RewritePolicyActionDialog, {
    props: { policy: p, customerCode: "123456", action, target },
    global: {
      plugins: [PrimeVue],
      stubs: { Dialog: defineComponent({ template: "<div><slot/><slot name='footer'/></div>" }) },
    },
  });
  return wrapper;
}
async function click(label: string) {
  await flushPromises();
  const button = wrapper.findAll("button").find((button) => button.text() === label);
  expect(button, label).toBeDefined();
  await button!.trigger("click");
  await flushPromises();
}

it("offers generation alongside coverage and renewal for the selected rewrite term", () => {
  list();
  const actions = wrapper.findComponent(RewriteDocumentActions);
  expect(actions.props()).toMatchObject({
    customerCode: "123456", quoteId: 9, compact: true, initialSourceKey: "quote",
    context: { contractType: "auto", lineOfBusinessId: 2 },
  });
  expect(wrapper.find('button[aria-label="Generate document"]').exists()).toBe(true);
  expect(wrapper.find('button[aria-label="Renew Policy"]').exists()).toBe(true);
});
async function finance(choice: string) {
  const select = wrapper
    .findAllComponents(Select)
    .find((select) => select.props("inputId") === "action-finance")!;
  select.vm.$emit("update:modelValue", choice);
  await flushPromises();
}
it("ports legacy row/action organization and keeps cancellations visible alongside historical terms", async () => {
  list([
    {
      ...policy(),
      recorded_status: "cancelled",
      cancellation_effective_at: "2027-02-01T00:01",
      in_force: true,
    },
    { ...policy(), id: 10, term_state: "expired", policy_number: "OLD" },
  ]);
  expect(wrapper.text()).toContain("Cancelled");
  expect(wrapper.text()).not.toContain("In force now");
  expect(wrapper.text()).not.toContain("Effective 2027-02-01");
  expect(wrapper.findAll("thead th").map((cell) => cell.text())).not.toContain("Financials");
  expect(wrapper.text()).not.toContain("OLD");
  expect(wrapper.find('[aria-label="Policy Change"]').attributes("disabled")).toBeDefined();
  await click("Show historical terms (1)");
  expect(wrapper.text()).toContain("OLD");
  await wrapper.find('[aria-label="More actions"]').trigger("click");
  const items = wrapper.findComponent(Menu).props("model") as {
    label?: string;
    disabled?: boolean;
  }[];
  expect(items.find((item) => item.label === "Cancel Policy")?.disabled).toBe(true);
  expect(items.find((item) => item.label === "Withdraw Cancellation")).toBeDefined();
});
it("opens the account Change action directly in focused new-change mode", async () => {
  list([policy()]);
  await wrapper.find('[aria-label="Policy Change"]').trigger("click");
  await flushPromises();
  expect(mocks.push).toHaveBeenCalledWith({
    name: "policy-rewrite-auto-changes",
    params: { customerCode: "123456", quoteId: 9 },
    query: { action: "new" },
  });
});
it("offers renewal cancellation for an imported root RWL term", async () => {
  list([{ ...policy(), opening_type: "RWL", renewal_of_id: null }]);
  await wrapper.find('[aria-label="More actions"]').trigger("click");
  const items = wrapper.findComponent(Menu).props("model") as {
    label?: string;
  }[];
  expect(items.find((item) => item.label === "Cancel Renewal from Start")).toBeDefined();
});
it("labels imported terms with unrecorded premium or assets", () => {
  list([{
    ...policy(),
    opening_premium_unrecorded: true,
    assets_unrecorded: true,
    is_historical_stub: true,
    financial_summary: {
      premium_complete: false,
      net_term_premium: null,
      pending_transactions: 1,
    },
  }]);
  expect(wrapper.text()).toContain("Premium unrecorded");
  expect(wrapper.text()).not.toContain("Assets unrecorded");
  expect(wrapper.text()).toContain("Historical stub");
  expect(wrapper.text()).toContain("Opening premium unrecorded");
});
it("routes Home policies to Home details and enables supported Home change and renewal actions", async () => {
  const homePolicy = { ...policy(), coverage_type: "home", line_of_business_name: "Home" };
  list([homePolicy]);
  await wrapper.find('[aria-label="View issued rewrite policy"]').trigger("click");
  expect(mocks.push).toHaveBeenCalledWith({
    name: "policy-rewrite-home-detail",
    params: { customerCode: "123456", quoteId: 9 },
  });
  expect(wrapper.find('[aria-label="Policy Change"]').attributes("disabled")).toBeUndefined();
  expect(wrapper.find('[aria-label="Renew Policy"]').attributes("disabled")).toBeUndefined();
  await wrapper.find('[aria-label="Policy Change"]').trigger("click");
  await flushPromises();
  expect(mocks.push).toHaveBeenLastCalledWith({
    name: "policy-rewrite-home-changes",
    params: { customerCode: "123456", quoteId: 9 },
    query: { action: "new" },
  });
});
it("shows only Issued for future terms without coverage subtext or financial badges", () => {
  list();
  const row = wrapper.find("tbody tr");
  expect(row.text()).toContain("Issued");
  expect(row.text()).not.toContain("Future");
  expect(row.text()).not.toContain("in force");
  expect(row.text()).not.toContain("Pending");
});
it("lazily loads recorded transactions, distinguishes ledger IDs and excludes unissued drafts", async () => {
  const c = changes();
  c.changes = [
    {
      id: 7,
      status: "issued",
      source_change_id: null,
      effective_at: "2027-02-01T00:01",
      premium: null,
      notes: "Recorded change",
      contract_snapshot: c.opening_contract,
      created_at: "",
      issued_at: "2026-12-02",
      bound_at: null,
      reversed_at: null,
      reviewed: false,
      transactions: [
        {
          ...policy().transaction!,
          id: 1,
          transaction_type: "PCH",
          premium: null,
          reversal_of_id: null,
        },
      ],
    },
    {
      id: 8,
      status: "draft",
      source_change_id: 7,
      effective_at: "2027-03-01T00:01",
      premium: 2,
      notes: "Not recorded",
      contract_snapshot: c.opening_contract,
      created_at: "",
      issued_at: null,
      bound_at: null,
      reversed_at: null,
      reviewed: false,
      transactions: [],
    },
  ];
  mocks.changes.mockResolvedValue(c);
  list();
  expect(mocks.changes).not.toHaveBeenCalled();
  wrapper.findComponent(DataTable).vm.$emit("update:expandedRows", { 9: true });
  wrapper.findComponent(DataTable).vm.$emit("row-expand", { data: policy() });
  await flushPromises();
  expect(wrapper.text()).toContain("Recorded change");
  expect(wrapper.text()).toContain("Unknown");
  const tables = wrapper.findAll("table");
  expect(
    tables[0]!
      .find("thead")
      .findAll("th")
      .map((cell) => cell.text()),
  ).not.toContain("Financials");
  expect(tables[1]!.findAll("thead th").map((cell) => cell.text())).toContain("Financials");
  expect(tables[1]!.text()).toContain("Pending");
  expect(tables[1]!.findAll("button").some((button) => button.text() === "Confirm")).toBe(true);
  expect(wrapper.text()).not.toContain("Recorded transactions, including reversals.");
  expect(wrapper.text()).not.toContain("unissued change draft(s)");
  expect(wrapper.text()).not.toContain("Open Policy Changes");
  expect(wrapper.text()).not.toContain("Not recorded");
  expect(
    wrapper
      .findAllComponents(DataTable)[1]!
      .props("value")!
      .map((row: { key: string }) => row.key),
  ).toEqual(["change-1", "opening-1"]);
});
it("offers adjustments only for confirmed cancellation and restoration transactions", async () => {
  const lifecycle = (
    id: number,
    transaction_type: "XLC" | "XLC_REV" | "PCH_VOID" | "ADJ",
    status: "pending" | "confirmed",
  ) => ({
    ...policy().transaction!,
    id,
    transaction_type,
    premium: -10,
    status,
    cancellation_id: 6,
    original_change_transaction_id: null,
    renewal_transaction_id: null,
    inverse_of_id: null,
    adjustment_of_id: transaction_type === "ADJ" ? 5 : null,
    reason: transaction_type === "ADJ" ? "Existing correction" : null,
  });
  mocks.history.mockResolvedValue({
    ...history(),
    transactions: [
      lifecycle(5, "XLC", "confirmed"),
      lifecycle(6, "XLC_REV", "confirmed"),
      lifecycle(7, "XLC", "pending"),
      lifecycle(8, "PCH_VOID", "confirmed"),
      lifecycle(9, "ADJ", "confirmed"),
    ],
  });
  list();
  wrapper.findComponent(DataTable).vm.$emit("update:expandedRows", { 9: true });
  wrapper.findComponent(DataTable).vm.$emit("row-expand", { data: policy() });
  await flushPromises();
  const ledger = wrapper.findAllComponents(DataTable)[1]!;
  expect(ledger.findAll("button").filter((button) => button.text() === "Adjust")).toHaveLength(2);
  expect(ledger.findAll("button").filter((button) => button.text() === "Confirm")).toHaveLength(2);
});
it("shows history failures explicitly instead of presenting an empty successful ledger", async () => {
  mocks.history.mockRejectedValue(new Error("History unavailable"));
  list();
  wrapper.findComponent(DataTable).vm.$emit("update:expandedRows", { 9: true });
  wrapper.findComponent(DataTable).vm.$emit("row-expand", { data: policy() });
  await flushPromises();
  expect(wrapper.text()).toContain("History unavailable");
  expect(wrapper.text()).not.toContain("No recorded transactions found");
});
it("requires exact impact confirmation and an explicit finance choice for ordinary cancellation", async () => {
  dialog("cancel");
  await click("Preview cancellation impact");
  expect(mocks.preview).toHaveBeenCalledWith(
    "123456",
    9,
    { version: 4, effective_at: "2027-01-01T00:01" },
    false,
  );
  wrapper.findComponent(Checkbox).vm.$emit("update:modelValue", true);
  await finance("pending");
  await click("Confirm Cancellation");
  expect(mocks.cancel).toHaveBeenCalledWith(
    "123456",
    9,
    {
      version: 4,
      affected_change_ids: [7, 5],
      financials: null,
      reason: null,
      effective_at: "2027-01-01T00:01",
      premium: null,
    },
    false,
  );
  expect(wrapper.emitted("saved")).toHaveLength(1);
});
it("invalidates impact when the effective minute changes", async () => {
  dialog("cancel");
  await click("Preview cancellation impact");
  await wrapper.find("#cancel-effective").setValue("2027-02-01T00:01");
  expect(wrapper.text()).not.toContain("2 later change(s)");
});
it("renewal cancellation never submits an arbitrary premium or effective date", async () => {
  dialog("renewal-cancel", { ...policy(), renewal_of_id: 3 });
  await click("Preview cancellation impact");
  expect(mocks.preview).toHaveBeenCalledWith("123456", 9, { version: 4 }, true);
  expect(wrapper.find("#cancel-premium").exists()).toBe(false);
  wrapper.findComponent(Checkbox).vm.$emit("update:modelValue", true);
  await finance("pending");
  await click("Confirm Cancellation");
  expect(mocks.cancel).toHaveBeenCalledWith(
    "123456",
    9,
    {
      version: 4,
      affected_change_ids: [7, 5],
      financials: null,
      reason: null,
    },
    true,
  );
});
it.each(["2026-12-01T12:01", "2026-12-01T12:00"])(
  "withdraws the same cancellation using date-based action at %s Toronto",
  async (effective) => {
    const h = history();
    h.cancellations = [
      {
        id: 6,
        cancellation_type: "renewal",
        effective_at: effective,
        bound_at: "",
        reason: null,
        restored_at: null,
        restoration_type: null,
        affected_change_ids: [],
        invalidated_draft_ids: [],
      },
    ];
    mocks.history.mockResolvedValue(h);
    dialog("restore");
    await flushPromises();
    await finance("pending");
    await click("Withdraw Cancellation");
    expect(mocks.restore).toHaveBeenCalledWith("123456", 9, 6, {
      version: 4,
      action: effective.endsWith("12:01") ? "rescind" : "reinstate",
      financials: null,
    });
  },
);
it("preserves cancellation inputs after a conflict and never automatically retries", async () => {
  mocks.cancel.mockRejectedValue({
    response: { status: 409, data: { message: "Impact changed." } },
  });
  dialog("cancel");
  wrapper.findComponent(InputNumber).vm.$emit("update:modelValue", -123.45);
  await click("Preview cancellation impact");
  wrapper.findComponent(Checkbox).vm.$emit("update:modelValue", true);
  await finance("pending");
  await click("Confirm Cancellation");
  expect(wrapper.text()).toContain("Your inputs are retained");
  expect(wrapper.findComponent(InputNumber).props("modelValue")).toBe(-123.45);
  expect(mocks.cancel).toHaveBeenCalledTimes(1);
  expect(wrapper.emitted("saved")).toBeUndefined();
  expect(
    wrapper
      .findAll("button")
      .find((button) => button.text() === "Confirm Cancellation")!
      .attributes("disabled"),
  ).toBeDefined();
});
it("requires original financials before a linked inverse and scopes lifecycle confirmation", async () => {
  const h = history();
  const original = {
    ...policy().transaction!,
    transaction_type: "XLC" as const,
    cancellation_id: 6,
    original_change_transaction_id: null,
    renewal_transaction_id: 1,
    inverse_of_id: null,
    adjustment_of_id: null,
    reason: null,
  };
  const inverse = {
    ...original,
    id: 2,
    transaction_type: "XLC_REV" as const,
    premium: -1000.01,
    renewal_transaction_id: null,
    inverse_of_id: 1,
  };
  h.transactions = [original, inverse];
  mocks.history.mockResolvedValue(h);
  dialog("finance", policy(), {
    key: "lifecycle-2",
    ledger: "lifecycle",
    transaction: inverse,
    recordedAt: null,
    notes: null,
  });
  await flushPromises();
  expect(wrapper.text()).toContain("Confirm the original transaction first");
  expect(wrapper.findComponent(InputNumber).props("disabled")).toBe(true);
  wrapper.unmount();
  h.transactions[0] = { ...original, status: "confirmed" };
  dialog("finance", policy(), {
    key: "lifecycle-2",
    ledger: "lifecycle",
    transaction: inverse,
    recordedAt: null,
    notes: null,
  });
  await flushPromises();
  await wrapper.find("#action-month").setValue("2026-12");
  await click("Confirm Financials");
  expect(mocks.finalizeLifecycle).toHaveBeenCalledWith("123456", 9, 2, {
    version: 4,
    premium: -1000.01,
    statement_month: "2026-12",
  });
  expect(mocks.finalizeChange).not.toHaveBeenCalled();
});
it.each([
  ["pending", null],
  ["confirmed", { statement_month: "2027-01" }],
] as const)("records a signed lifecycle adjustment with %s financials", async (choice, financials) => {
  const original = {
    ...policy().transaction!,
    id: 5,
    transaction_type: "XLC" as const,
    premium: -100,
    status: "confirmed" as const,
    cancellation_id: 6,
    original_change_transaction_id: null,
    renewal_transaction_id: null,
    inverse_of_id: null,
    adjustment_of_id: null,
    reason: null,
  };
  mocks.history.mockResolvedValue({ ...history(), transactions: [original] });
  dialog("adjust", policy(), {
    key: "lifecycle-5",
    ledger: "lifecycle",
    transaction: original,
    recordedAt: null,
    notes: null,
  });
  await flushPromises();
  expect(wrapper.findComponent(InputNumber).props("modelValue")).toBeNull();
  wrapper.findComponent(InputNumber).vm.$emit("update:modelValue", -300);
  await wrapper.find("#adjustment-reason").setValue("Insurer statement correction");
  await finance(choice);
  if (choice === "confirmed") await wrapper.find("#action-month").setValue("2027-01");
  await click("Record Adjustment");
  expect(mocks.adjustLifecycle).toHaveBeenCalledExactlyOnceWith("123456", 9, 5, {
    version: 4,
    premium: -300,
    reason: "Insurer statement correction",
    financials,
  });
  expect(wrapper.emitted("saved")).toHaveLength(1);
});
it("confirms a zero opening with its saved version and no premium override", async () => {
  dialog("finance", policy(), {
    key: "opening-1",
    ledger: "opening",
    transaction: { ...policy().transaction!, premium: 0 },
    recordedAt: null,
    notes: null,
  });
  await flushPromises();
  await wrapper.find("#action-month").setValue("2026-12");
  await click("Confirm Financials");
  expect(mocks.finalize).toHaveBeenCalledWith("123456", 9, {
    version: 4,
    statement_month: "2026-12",
  });
});
it("does not take a fresh version to bypass a stale financial dialog", async () => {
  mocks.history.mockResolvedValue({ ...history(), version: 5 });
  dialog("finance", policy(), {
    key: "opening-1",
    ledger: "opening",
    transaction: policy().transaction!,
    recordedAt: null,
    notes: null,
  });
  await flushPromises();
  await wrapper.find("#action-month").setValue("2026-12");
  expect(wrapper.text()).toContain("Close this dialog and reload");
  expect(
    wrapper
      .findAll("button")
      .find((button) => button.text() === "Confirm Financials")!
      .attributes("disabled"),
  ).toBeDefined();
  expect(mocks.finalize).not.toHaveBeenCalled();
});
it.each([
  ["2026-08-31", 6, "2027-02-28"],
  ["2024-02-29", 12, "2025-02-28"],
  ["2026-01-01", 6, "2026-07-01"],
  ["2026-01-01", 12, "2027-01-01"],
] as const)("calculates Auto term end from %s plus %s months", (start, months, expected) => {
  expect(autoTermEnd(start, months)).toBe(expected);
});
it("does not apply personal Auto terms to commercial business segments", () => {
  expect(
    personalAutoTerm({
      ...policy(),
      line_of_business_name: "Auto",
      line_of_business_segment: "commercial",
    }),
  ).toBe(false);
});
it("does not apply personal Auto terms to Home policies", () => {
  expect(
    personalAutoTerm({
      coverage_type: "home",
      line_of_business_name: "Homeowners",
      line_of_business_segment: "personal",
      contract_data: { property: {} },
    }),
  ).toBe(false);
});
it("defaults a Home renewal to one calendar year and prepares it in the Home editor", async () => {
  const homePolicy = { ...policy(), coverage_type: "home", line_of_business_name: "Home" };
  const renewal = {
    ...homePolicy,
    id: 12,
    version: 5,
    status: "quote" as const,
    renewal_of_id: homePolicy.id,
    start_date: homePolicy.expiry_date,
    expiry_date: "2029-01-01",
  };
  mocks.options.mockResolvedValue({
    version: homePolicy.version,
    selected_agreement_id: 2,
    can_issue: true,
    start_date: homePolicy.expiry_date,
    policy_number: homePolicy.policy_number,
    insurer_agreement_date: null,
    agreements: [{ id: 2, eligible: true, commission_basis: homePolicy.commission_basis }],
  });
  mocks.prepare.mockResolvedValue({ version: 5, renewal });

  dialog("renew", homePolicy);
  await flushPromises();
  expect(wrapper.find("#renew-expiry").element).toHaveProperty("value", "2029-01-01");
  expect(wrapper.text()).toContain("The property, coverages and addresses carry forward.");
  wrapper.findComponent(InputNumber).vm.$emit("update:modelValue", 2200);
  await click("Prepare Renewal Draft");

  expect(mocks.prepare).toHaveBeenCalledExactlyOnceWith("123456", 9, {
    version: homePolicy.version,
    commission_agreement_id: 2,
    expiry_date: "2029-01-01",
    premium: 2200,
  });
  expect(mocks.push).toHaveBeenCalledWith({
    name: "policy-rewrite-home-quote-edit",
    params: { customerCode: "123456", quoteId: 12 },
  });
  expect(wrapper.emitted("saved")).toHaveLength(1);
});
it("adds calendar months without tying the shared term-date helper to Auto rules", () => {
  expect(termEnd("2028-02-29", 12)).toBe("2029-02-28");
  expect(termEnd("2027-01-31", 1)).toBe("2027-02-28");
});
it.each([6, 12] as const)(
  "renews a %s-month term in one action without creating a user-visible draft",
  async (months) => {
    const draft = {
      ...policy(),
      id: 12,
      version: 1,
      status: "quote" as const,
      renewal_of_id: 9,
      premium: 0,
      start_date: "2028-01-01",
      expiry_date: autoTermEnd(policy().expiry_date, months),
    };
    mocks.options.mockResolvedValue({
      version: 4,
      selected_agreement_id: 2,
      can_issue: true,
      start_date: draft.start_date,
      policy_number: "RW-TEST",
      insurer_agreement_date: "2026-12-01",
      agreements: [{ id: 2, eligible: true, commission_basis: draft.commission_basis }],
    });
    mocks.renew.mockResolvedValue({ version: 5, renewal: { ...draft, status: "issued" } });
    dialog("renew");
    await flushPromises();
    expect(mocks.options).toHaveBeenCalledExactlyOnceWith("123456", 9);
    expect(wrapper.find("#renew-issued").exists()).toBe(false);
    expect(wrapper.text()).not.toContain("Load renewal agreements");
    expect(wrapper.find("#renew-expiry").exists()).toBe(false);
    expect(wrapper.find("details").attributes("open")).toBeUndefined();
    expect(wrapper.find("details summary").text()).toBe("Advanced Renewal Options");
    wrapper
      .findAllComponents(Select)
      .find((select) => select.props("inputId") === "renew-term")!
      .vm.$emit("update:modelValue", months);
    wrapper.findComponent(InputNumber).vm.$emit("update:modelValue", 0);
    expect(wrapper.text()).toContain("Prepare Renewal Draft");
    await finance("pending");
    await click("Renew Policy");
    expect(mocks.renew).toHaveBeenCalledExactlyOnceWith("123456", 9, {
      version: 4,
      commission_agreement_id: 2,
      expiry_date: draft.expiry_date,
      premium: 0,
      financials: null,
    });
    expect(wrapper.text()).not.toContain("Review renewal");
    expect(mocks.prepare).not.toHaveBeenCalled();
    expect(mocks.review).not.toHaveBeenCalled();
    expect(mocks.issue).not.toHaveBeenCalled();
    expect(wrapper.emitted("saved")).toHaveLength(1);
    expect(wrapper.emitted("close")).toHaveLength(1);
  },
);
it("retains renewal inputs and does not close when atomic renewal fails", async () => {
  mocks.options.mockResolvedValue({
    agreements: [{ id: 2, eligible: true, commission_basis: policy().commission_basis }],
  });
  mocks.renew.mockRejectedValue({
    response: { status: 409, data: { message: "The policy changed. Reload before renewing." } },
  });
  dialog("renew");
  await flushPromises();
  wrapper
    .findAllComponents(Select)
    .find((select) => select.props("inputId") === "renew-agreement")!
    .vm.$emit("update:modelValue", 2);
  wrapper.findComponent(InputNumber).vm.$emit("update:modelValue", 1000);
  await finance("pending");
  await click("Renew Policy");
  expect(wrapper.text()).toContain("The policy changed. Reload before renewing.");
  expect(wrapper.emitted("close")).toBeUndefined();
  expect(wrapper.emitted("saved")).toBeUndefined();
  expect(mocks.prepare).not.toHaveBeenCalled();
  expect(mocks.renew).toHaveBeenCalledOnce();
});
it("preselects the current renewal agreement and allows overriding it only in advanced options", async () => {
  const basis = policy().commission_basis;
  mocks.options.mockResolvedValue({
    version: 4,
    selected_agreement_id: policy().commission_agreement_id,
    can_issue: true,
    agreements: [
      { id: policy().commission_agreement_id, eligible: true, commission_basis: basis },
      {
        id: 22,
        eligible: true,
        commission_basis: {
          ...basis,
          company: { ...basis.company, label: "Totten Commercial", rate: "0.15" },
        },
      },
    ],
  });
  dialog("renew");
  await flushPromises();
  const select = wrapper
    .findAllComponents(Select)
    .find((item) => item.props("inputId") === "renew-agreement")!;
  expect(select.props("modelValue")).toBe(policy().commission_agreement_id);
  expect(wrapper.find("details").attributes("open")).toBeUndefined();
  expect(wrapper.find("details").text()).toContain("Change renewal agreement");
  select.vm.$emit("update:modelValue", 22);
  wrapper.findComponent(InputNumber).vm.$emit("update:modelValue", 1000);
  await finance("pending");
  await click("Renew Policy");
  expect(mocks.renew).toHaveBeenCalledWith(
    "123456",
    9,
    expect.objectContaining({ commission_agreement_id: 22 }),
  );
});
it("offers draft preparation before the 45-day issue window for coverage edits", async () => {
  mocks.options.mockResolvedValue({
    version: 4,
    selected_agreement_id: 2,
    can_issue: false,
    issuance_available_from: "2027-11-17",
    agreements: [{ id: 2, eligible: true, commission_basis: policy().commission_basis }],
  });
  mocks.prepare.mockResolvedValue({
    version: 5,
    renewal: { ...policy(), id: 42, status: "quote", renewal_of_id: 9 },
  });
  dialog("renew");
  await flushPromises();
  wrapper.findComponent(InputNumber).vm.$emit("update:modelValue", 1000);
  await finance("pending");
  expect(
    wrapper
      .findAll("button")
      .find((button) => button.text() === "Renew Policy")!
      .attributes("disabled"),
  ).toBeDefined();
  await click("Prepare Renewal Draft");
  expect(mocks.prepare).toHaveBeenCalledWith(
    "123456",
    9,
    expect.objectContaining({ commission_agreement_id: 2, premium: 1000 }),
  );
  expect(mocks.renew).not.toHaveBeenCalled();
  expect(mocks.push).toHaveBeenCalledWith({
    name: "policy-rewrite-auto-quote-edit",
    params: { customerCode: "123456", quoteId: 42 },
  });
});
it("ignores an older automatic agreement response after the policy version changes", async () => {
  let resolveOld!: (value: unknown) => void;
  mocks.options
    .mockReturnValueOnce(
      new Promise((resolve) => {
        resolveOld = resolve;
      }),
    )
    .mockResolvedValueOnce({
      version: 5,
      selected_agreement_id: 22,
      can_issue: true,
      agreements: [{ id: 22, eligible: true, commission_basis: policy().commission_basis }],
    });
  dialog("renew");
  await wrapper.setProps({ policy: { ...policy(), version: 5 } });
  await flushPromises();
  resolveOld({
    version: 4,
    selected_agreement_id: 2,
    agreements: [{ id: 2, eligible: true, commission_basis: policy().commission_basis }],
  });
  await flushPromises();
  const select = wrapper
    .findAllComponents(Select)
    .find((item) => item.props("inputId") === "renew-agreement")!;
  expect(select.props("modelValue")).toBe(22);
});
