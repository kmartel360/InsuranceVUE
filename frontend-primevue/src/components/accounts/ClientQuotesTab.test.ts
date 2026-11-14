import { afterEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, shallowMount, type VueWrapper } from "@vue/test-utils";
import { defineComponent } from "vue";
import ClientQuotesTab from "./ClientQuotesTab.vue";
import RewriteIssueDialog from "@/modules/policy-rewrite/components/RewriteIssueDialog.vue";
import type { PolicyRewriteQuote } from "@/services/policyRewriteApi";
import RewriteDocumentActions from "@/modules/policy-rewrite/components/RewriteDocumentActions.vue";
import type { Account } from "@/services/accountsApi";

const mocks = vi.hoisted(() => ({
  delete: vi.fn(),
  toast: vi.fn(),
  push: vi.fn(),
  listRewrite: vi.fn(),
  review: vi.fn(),
  issue: vi.fn(),
  withdraw: vi.fn(),
}));
vi.mock("@/services/policiesApi", () => ({ policiesApi: { delete: mocks.delete } }));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toast }) }));
vi.mock("vue-router", () => ({
  useRouter: () => ({
    push: mocks.push,
    currentRoute: { value: { fullPath: "/accounts/123456?tab=quotes" } },
  }),
}));
vi.mock("@/stores/tabs", () => ({ useTabStore: () => ({}) }));
vi.mock("@/services/policyRewriteApi", () => ({
  policyRewriteApi: {
    listAutoQuotes: mocks.listRewrite,
    reviewQuote: mocks.review,
    issueQuote: mocks.issue,
    withdrawQuote: mocks.withdraw,
  },
}));

let wrapper: VueWrapper | undefined;
afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
});

it("hides legacy creation and rows while keeping rewrite quote choices", async () => {
  wrapper = shallowMount(ClientQuotesTab, {
    props: {
      customerCode: "123456",
      quotes: [],
      hideLegacy: true,
      client: { policy_rewrite_available: true } as Account,
    },
    global: {
      directives: { tooltip: () => {} },
      stubs: {
        Button: defineComponent({
          name: "Button",
          props: ["label"],
          template: "<button>{{ label }}</button>",
        }),
      },
    },
  });
  const buttons = wrapper
    .findAllComponents({ name: "Button" })
    .map((button) => button.props().label);
  expect(buttons).not.toContain("New Quote");
  expect(buttons).toContain("New Auto Quote");
  expect(buttons).toContain("New Home Quote");
  expect(buttons).toContain("New Commercial Quote");
  expect(wrapper.findAllComponents({ name: "DataTable" })).toHaveLength(1);
  expect(wrapper.findComponent({ name: "NewPolicyDialog" }).exists()).toBe(false);
});

async function openDelete(version: number | undefined = 2) {
  mocks.listRewrite.mockResolvedValue([]);
  wrapper = shallowMount(ClientQuotesTab, {
    props: { quotes: [], customerCode: "123456" },
    global: {
      stubs: {
        Dialog: defineComponent({
          props: ["visible"],
          template: "<div v-if='visible'><slot /><slot name='footer' /></div>",
        }),
        Button: defineComponent({
          props: ["label"],
          emits: ["click"],
          template: "<button @click='$emit(\"click\")'>{{ label }}</button>",
        }),
        DataTable: true,
        Column: true,
      },
    },
  });
  // Script-setup bindings are exposed to the render context, not the public instance.
  const vm = wrapper.vm as typeof wrapper.vm & {
    onOpenDeleteConfirm: (quote: { id: number; policy_number: string; version?: number }) => void;
  };
  vm.onOpenDeleteConfirm({
    id: 643,
    policy_number: "QUOTE-643",
    ...(version == null ? {} : { version }),
  });
  await flushPromises();
  return wrapper;
}

async function openRewriteRows(rows: PolicyRewriteQuote[]) {
  mocks.listRewrite.mockResolvedValue(rows);
  wrapper = shallowMount(ClientQuotesTab, {
    props: { quotes: [], customerCode: "123456", rewriteQuotes: rows },
    global: {
      stubs: {
        Dialog: defineComponent({
          props: ["visible"],
          template: "<div v-if='visible'><slot /><slot name='footer' /></div>",
        }),
        Button: defineComponent({
          props: ["label"],
          emits: ["click"],
          template: "<button @click='$emit(\"click\")'>{{ label }}</button>",
        }),
        DataTable: true,
        Column: true,
      },
    },
  });
  await flushPromises();
  return wrapper;
}

it("deletes with the loaded version and reloads only after success", async () => {
  mocks.delete.mockResolvedValue(undefined);
  const component = await openDelete();
  await component
    .findAll("button")
    .find((button) => button.text() === "Delete")!
    .trigger("click");
  await flushPromises();
  expect(mocks.delete).toHaveBeenCalledWith(643, 2);
  expect(component.emitted("reload")).toHaveLength(1);
  expect(component.text()).not.toContain("This cannot be undone.");
});

it("retains confirmation on a conflict without fetching a new version or retrying", async () => {
  mocks.delete.mockRejectedValue({
    response: { status: 409, data: { message: "Reload and review before retrying." } },
  });
  const component = await openDelete();
  await component
    .findAll("button")
    .find((button) => button.text() === "Delete")!
    .trigger("click");
  await flushPromises();
  expect(mocks.delete).toHaveBeenCalledTimes(1);
  expect(component.emitted("reload")).toBeUndefined();
  expect(component.text()).toContain("This cannot be undone.");
  expect(mocks.toast).toHaveBeenCalledWith(
    expect.objectContaining({
      severity: "error",
      detail: "Reload and review before retrying.",
    }),
  );
});

it("reports an invalid loaded version without submitting a deletion", async () => {
  const component = await openDelete(0);
  await component
    .findAll("button")
    .find((button) => button.text() === "Delete")!
    .trigger("click");
  await flushPromises();
  expect(mocks.delete).not.toHaveBeenCalled();
  expect(component.emitted("reload")).toBeUndefined();
  expect(mocks.toast).toHaveBeenCalledWith(
    expect.objectContaining({
      detail: "The loaded quote has no valid version. Reload and review before deleting.",
    }),
  );
});

it("opens rewrite quote creation and editing as account-scoped pages", async () => {
  const component = await openDelete();
  const vm = component.vm as typeof component.vm & {
    openNewAutoRewriteQuote: () => void;
    openNewHomeRewriteQuote: () => void;
    openEditRewriteQuote: (quote: { id: number; coverage_type?: string }) => void;
    openRewriteDetail: (quote: { id: number; coverage_type?: string; status: string }) => void;
  };
  vm.openNewAutoRewriteQuote();
  expect(mocks.push).toHaveBeenCalledWith({
    name: "policy-rewrite-auto-quote-new",
    params: { customerCode: "123456" },
    query: { returnTo: "/accounts/123456?tab=quotes" },
  });

  vm.openNewHomeRewriteQuote();
  expect(mocks.push).toHaveBeenLastCalledWith({
    name: "policy-rewrite-home-quote-new",
    params: { customerCode: "123456" },
    query: { returnTo: "/accounts/123456?tab=quotes" },
  });
  vm.openEditRewriteQuote({ id: 9 });
  expect(mocks.push).toHaveBeenCalledWith({
    name: "policy-rewrite-auto-quote-edit",
    params: { customerCode: "123456", quoteId: 9 },
    query: { returnTo: "/accounts/123456?tab=quotes" },
  });
  vm.openEditRewriteQuote({ id: 10, coverage_type: "home" });
  expect(mocks.push).toHaveBeenLastCalledWith({
    name: "policy-rewrite-home-quote-edit",
    params: { customerCode: "123456", quoteId: 10 },
    query: { returnTo: "/accounts/123456?tab=quotes" },
  });
  vm.openRewriteDetail({ id: 11, coverage_type: "home", status: "issued" });
  expect(mocks.push).toHaveBeenLastCalledWith({
    name: "policy-rewrite-home-detail",
    params: { customerCode: "123456", quoteId: 11 },
  });
  vm.openRewriteDetail({ id: 12, coverage_type: "home", status: "quote" });
  expect(mocks.push).toHaveBeenLastCalledWith({
    name: "policy-rewrite-home-quote-edit",
    params: { customerCode: "123456", quoteId: 12 },
    query: { returnTo: "/accounts/123456?tab=quotes" },
  });
  vm.openRewriteDetail({ id: 13, coverage_type: "auto", status: "quote" });
  expect(mocks.push).toHaveBeenLastCalledWith({
    name: "policy-rewrite-auto-quote-edit",
    params: { customerCode: "123456", quoteId: 13 },
    query: { returnTo: "/accounts/123456?tab=quotes" },
  });
  vm.openRewriteDetail({ id: 14, coverage_type: "auto", status: "withdrawn" });
  expect(mocks.push).toHaveBeenLastCalledWith({
    name: "policy-rewrite-auto-detail",
    params: { customerCode: "123456", quoteId: 14 },
  });
});

it("offers document generation for saved rewrite quotes with the row's source", () => {
  const row: PolicyRewriteQuote = {
    id: 9,
    version: 7,
    client_customer_code: "123456",
    status: "quote",
    contract_type: "auto",
    line_of_business_id: 2,
    policy_number: null,
    start_date: "2026-01-01",
    expiry_date: "2027-01-01",
    premium: null,
    contract_data: { vehicles: [], drivers: [] },
    insurance_company_id: 1,
    insurance_company_name: "Example Insurer",
    line_of_business_name: "Auto",
    commission_agreement_id: 1,
    brokerage_branch_agreement_id: null,
    user_commission_agreement_id: null,
    brokerage_id: 1,
    branch_id: 1,
    writing_user_id: 1,
    statement_month: null,
    named_insureds: [],
    notes: null,
    issued_at: null,
    created_at: null,
    updated_at: null,
    transaction: null,
    commission_basis: {
      company: { id: 1, name: "Example Insurer", rate: ".15", label: null },
      line_of_business: { id: 2, name: "Auto" },
      brokerage: { agreement_id: null, id: 1, percentage: "10" },
      branch: { id: 1, percentage: "25" },
      agent: { agreement_id: null, id: 1, percentage: "65", allow_chargeback: false },
      transaction_type: "NBS",
      effective_date: "2026-01-01",
    },
  };
  wrapper = shallowMount(ClientQuotesTab, {
    props: { quotes: [], customerCode: "123456", rewriteQuotes: [row] },
    global: {
      directives: { tooltip: {} },
      stubs: {
        DataTable: defineComponent({
          props: { value: { type: Array, default: () => [] } },
          template: "<div v-if='value.length'><slot /></div>",
        }),
        Column: defineComponent({
          setup(_props, { slots }) {
            return () => slots.body?.({ data: row });
          },
        }),
        Button: true,
      },
    },
  });
  const actions = wrapper.findComponent(RewriteDocumentActions);
  expect(actions.exists()).toBe(true);
  expect(actions.props()).toMatchObject({
    customerCode: "123456",
    quoteId: 9,
    compact: true,
    initialSourceKey: "quote",
    context: { contractType: "auto", lineOfBusinessId: 2 },
  });
});

it("opens rewrite issue confirmation without issuing or navigating before confirmation", async () => {
  const component = await openDelete();
  const vm = component.vm as typeof component.vm & {
    issueRewriteQuote: (quote: { id: number; version: number }) => Promise<void>;
  };
  await vm.issueRewriteQuote({ id: 9, version: 4 });
  await flushPromises();
  const dialog = component.findComponent(RewriteIssueDialog);
  expect(dialog.props()).toMatchObject({
    modelValue: true,
    customerCode: "123456",
    quote: { id: 9, version: 4 },
  });
  expect(mocks.issue).not.toHaveBeenCalled();
  expect(mocks.review).not.toHaveBeenCalled();
  expect(mocks.push).not.toHaveBeenCalled();
  expect(mocks.toast).not.toHaveBeenCalled();
  dialog.vm.$emit("issued", { id: 9, transaction: { status: "confirmed" } });
  await flushPromises();
  expect(mocks.push).not.toHaveBeenCalled();
  expect(component.emitted("reload")).toEqual([["policies"]]);
  expect(mocks.toast).toHaveBeenCalledWith(
    expect.objectContaining({
      severity: "success",
      detail: "The policy was issued and its financials finalized.",
    }),
  );
});

it("keeps withdrawn rewrite quotes visible but never offers edit, issue or another withdrawal", async () => {
  const archived = {
    id: 80,
    version: 4,
    status: "withdrawn",
    policy_number: "RW-80",
  } as PolicyRewriteQuote;
  const component = await openRewriteRows([archived]);
  const vm = component.vm as typeof component.vm & {
    unissuedRewriteQuotes: PolicyRewriteQuote[];
    openWithdrawRewriteQuote: (quote: PolicyRewriteQuote) => void;
    withdrawingRewriteQuote: PolicyRewriteQuote | null;
  };
  expect(vm.unissuedRewriteQuotes.map((quote) => quote.status)).toEqual(["withdrawn"]);
  expect(component.text()).toContain("Policy-rewrite quotes");
  vm.openWithdrawRewriteQuote(archived);
  expect(vm.withdrawingRewriteQuote).toBeNull();
  expect(mocks.withdraw).not.toHaveBeenCalled();
});

it("withdraws an unissued rewrite quote with its loaded version and reloads after success", async () => {
  const draft = {
    id: 81,
    version: 6,
    status: "quote",
    policy_number: "RW-81",
  } as PolicyRewriteQuote;
  mocks.withdraw.mockResolvedValue({ ...draft, status: "withdrawn", version: 7 });
  const component = await openRewriteRows([draft]);
  const vm = component.vm as typeof component.vm & {
    openWithdrawRewriteQuote: (quote: PolicyRewriteQuote) => void;
    withdrawRewriteQuote: () => Promise<void>;
    withdrawingRewriteQuote: PolicyRewriteQuote | null;
  };
  vm.openWithdrawRewriteQuote(draft);
  expect(vm.withdrawingRewriteQuote?.id).toBe(81);
  await vm.withdrawRewriteQuote();
  expect(mocks.withdraw).toHaveBeenCalledExactlyOnceWith("123456", 81, 6);
  expect(component.emitted("reload")).toHaveLength(1);
  expect(vm.withdrawingRewriteQuote).toBeNull();
  expect(mocks.toast).toHaveBeenCalledWith(expect.objectContaining({ summary: "Draft withdrawn" }));
});

it("retains withdrawal confirmation on conflict and never retries automatically", async () => {
  const draft = {
    id: 82,
    version: 2,
    status: "quote",
    policy_number: "RW-82",
  } as PolicyRewriteQuote;
  mocks.withdraw.mockRejectedValue({
    response: { status: 409, data: { message: "Reload this quote." } },
  });
  const component = await openRewriteRows([draft]);
  const vm = component.vm as typeof component.vm & {
    openWithdrawRewriteQuote: (quote: PolicyRewriteQuote) => void;
    withdrawRewriteQuote: () => Promise<void>;
    withdrawingRewriteQuote: PolicyRewriteQuote | null;
    withdrawRewriteError: string;
    withdrawRewriteConflict: boolean;
  };
  vm.openWithdrawRewriteQuote(draft);
  await vm.withdrawRewriteQuote();
  await vm.withdrawRewriteQuote();
  expect(mocks.withdraw).toHaveBeenCalledExactlyOnceWith("123456", 82, 2);
  expect(component.emitted("reload")).toBeUndefined();
  expect(vm.withdrawingRewriteQuote?.id).toBe(82);
  expect(vm.withdrawRewriteError).toContain("Reload this quote.");
  expect(vm.withdrawRewriteConflict).toBe(true);
});

it("reloads rewrite quotes only on explicit dialog reload without issuing or navigating", async () => {
  const component = await openDelete();
  const vm = component.vm as typeof component.vm & {
    issueRewriteQuote: (quote: { id: number; version: number }) => void;
  };
  vm.issueRewriteQuote({ id: 9, version: 4 });
  await flushPromises();
  component.findComponent(RewriteIssueDialog).vm.$emit("reload");
  await flushPromises();
  expect(component.emitted("reload")).toEqual([[]]);
  expect(component.findComponent(RewriteIssueDialog).props()).toMatchObject({
    modelValue: false,
  });
  expect(mocks.issue).not.toHaveBeenCalled();
  expect(mocks.push).not.toHaveBeenCalled();
});
it.each(["pending", "confirmed"])(
  "switches to policies after issue with %s financials",
  async (status) => {
    const component = await openDelete();
    const vm = component.vm as typeof component.vm & {
      issueRewriteQuote: (quote: { id: number; version: number }) => void;
    };
    vm.issueRewriteQuote({ id: 9, version: 4 });
    await flushPromises();
    component.findComponent(RewriteIssueDialog).vm.$emit("issued", {
      id: 9,
      status: "issued",
      transaction: { status },
    });
    await flushPromises();
    expect(component.emitted("reload")).toEqual([["policies"]]);
    expect(mocks.push).not.toHaveBeenCalled();
    expect(component.findComponent(RewriteIssueDialog).props()).toMatchObject({
      modelValue: false,
    });
  },
);
