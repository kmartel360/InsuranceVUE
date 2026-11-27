import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
vi.mock("@/stores/auth", () => ({ useAuthStore: () => ({ isAdmin: true }) }));
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import ToastService from "primevue/toastservice";
import Button from "primevue/button";
import DataTable from "primevue/datatable";
import Tab from "primevue/tab";
import Dialog from "primevue/dialog";
import PolicyRewriteAutoDetailPage from "./PolicyRewriteAutoDetailPage.vue";
import RewriteSnapshotFields from "../components/RewriteSnapshotFields.vue";
import RewritePolicyDocumentsPanel from "../components/RewritePolicyDocumentsPanel.vue";
import RewriteDocumentActions from "../components/RewriteDocumentActions.vue";
import ApplicationRemarks from "../components/RewriteAutoApplicationRemarks.vue";
import type {
  PolicyRewriteRevisionDetail,
  RewriteContractSnapshot,
  PolicyRewriteChange,
} from "@/services/policyRewriteApi";
import routes from "../router";

const mocks = vi.hoisted(() => ({
  get: vi.fn(),
  push: vi.fn(),
  title: vi.fn(),
  finalize: vi.fn(),
  changes: vi.fn(),
  command: vi.fn(),
  cancellations: vi.fn(),
}));
vi.mock("@/services/policyRewriteApi", async (original) => ({
  ...(await original<typeof import("@/services/policyRewriteApi")>()),
  policyRewriteApi: {
    getAutoRevisions: mocks.get,
    finalizeAutoFinancials: mocks.finalize,
    listAutoChanges: mocks.changes,
    commandAutoChange: mocks.command,
    listAutoCancellations: mocks.cancellations,
  },
}));
vi.mock("@/stores/tabs", () => ({ useTabStore: () => ({ setTitle: mocks.title }) }));
vi.mock("vue-router", () => ({
  useRouter: () => ({
    push: mocks.push,
    currentRoute: { value: { fullPath: "/accounts/123456/policy-rewrite/auto-quotes/9" } },
  }),
}));

const snapshot: RewriteContractSnapshot = {
  quote_id: 9,
  policy_number: "RW-AUTO-9",
  insurance_company_id: 1,
  line_of_business_id: 2,
  start_date: "2026-12-01",
  expiry_date: "2027-12-01",
  premium: "0.00",
  statement_month: null,
  named_insureds: [
    {
      member_id: 7,
      company_name: null,
      first_name: "Saved",
      last_name: "Insured",
      date_of_birth: null,
    },
  ],
  contract_data: {
    vehicles: [
      {
        vehicle_key: "car-1",
        year: 2022,
        make: "Honda",
        model: "Civic",
        business_km: null,
        coverages: [
          { coverage_code: "tpl", state: "included", limit_amount: "2000000", deductible: "0.00" },
          { coverage_code: "opcf_5a", state: "excluded" },
          { coverage_code: "collision", state: "unknown" },
          {
            coverage_code: "accident_benefits",
            state: "included",
            notes: '{"dependant_care":"none","income_replacement":"800"}',
          },
        ],
      },
    ],
    drivers: [
      {
        member_id: 7,
        first_name: "Saved",
        last_name: "Driver",
        role: "principal",
        principal_vehicle_key: "car-1",
        vehicle_assignments: [{ vehicle_key: "car-1", role: "principal" }],
        suspensions: [{ date: "2025-01-01", duration_months: 0 }],
        claims: [{ at_fault: false, description: "Saved claim", payments: { collision: 0 } }],
        convictions: [],
        lapses: [],
      },
    ],
  },
  policy_information: {},
  resolved_addresses: {
    mailing: { address1: "10 Saved Street", city: "Ottawa" },
    risk: { address1: "20 Saved Risk Road", city: "Toronto" },
  },
  commission_basis: {
    company: { id: 1, name: "Saved Insurer", rate: "0.1250", label: "Saved agreement" },
    line_of_business: { id: 2, name: "Personal Auto" },
    brokerage: { agreement_id: 3, id: 4, percentage: "20" },
    branch: { id: 5, percentage: "80" },
    agent: { agreement_id: 6, id: 7, percentage: "50", allow_chargeback: false },
    transaction_type: "NBS",
    effective_date: "2026-12-01",
  },
};
function fixture(): PolicyRewriteRevisionDetail {
  return {
    quote_id: 9,
    version: 5,
    status: "issued",
    issued_at: "2026-11-06T15:00:00",
    transaction: {
      id: 1,
      transaction_type: "NBS",
      effective_date: "2026-12-01",
      premium: 0,
      statement_month: null,
      status: "pending",
      gross_commission: null,
      brokerage_amount: null,
      branch_amount: null,
      agent_amount: null,
    },
    revisions: [
      {
        id: 12,
        quote_version: 4,
        revision_type: "issue",
        created_at: "2026-11-06T15:00:00",
        created_by_user_id: 2,
        contract_snapshot: structuredClone(snapshot),
      },
      {
        id: 11,
        quote_version: 4,
        revision_type: "review",
        created_at: "2026-11-06T14:00:00",
        created_by_user_id: 2,
        contract_snapshot: structuredClone(snapshot),
      },
    ],
  };
}
function savedDraft(): PolicyRewriteChange {
  return {
    id: 20,
    status: "draft",
    source_change_id: null,
    effective_at: "2027-01-01T15:30",
    premium: 0,
    notes: null,
    contract_snapshot: structuredClone(snapshot),
    created_at: "2026-11-07T15:00:00",
    issued_at: null,
    bound_at: null,
    reversed_at: null,
    reviewed: true,
    transactions: [],
  };
}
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
  vi.resetAllMocks();
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  mocks.get.mockResolvedValue(fixture());
  mocks.changes.mockResolvedValue({ version: 5, changes: [] });
  mocks.cancellations.mockResolvedValue({ version: 5, transactions: [], cancellations: [] });
});
afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});
async function expandSavedRows() {
  for (const table of wrapper.findAllComponents(DataTable)) {
    table.vm.$emit(
      "update:expandedRows",
      Object.fromEntries(
        (table.props("value") ?? []).map((row: Record<string, unknown>) => [
          String(row[table.props("dataKey") as string]),
          true,
        ]),
      ),
    );
  }
  await flushPromises();
}
async function open(quoteId = "9", expand = true, revisionId?: string | (string | null)[]) {
  wrapper = mount(PolicyRewriteAutoDetailPage, {
    props: { customerCode: "123456", quoteId, revisionId },
    global: {
      plugins: [PrimeVue, ToastService],
      stubs: { teleport: true, RewritePolicyDocumentsPanel: true },
    },
  });
  await flushPromises();
  if (expand) await expandSavedRows();
}
async function showFinancials() {
  await wrapper
    .findAllComponents(Tab)
    .find((tab) => tab.props().value === "financials")!
    .trigger("click");
  await flushPromises();
  expect(wrapper.find("section[aria-label='Issued new-business financials']").isVisible()).toBe(
    true,
  );
}

describe("Rewrite saved contract detail", () => {
  it("shows one read-only remarks form with the exact selected historical print source", async () => {
    const data = structuredClone(fixture());
    const issued = data.revisions.find((row) => row.revision_type === "issue")!;
    issued.contract_snapshot.contract_data.application_remarks = {
      referral_reason: "Historical remarks",
    };
    mocks.get.mockResolvedValue(data);
    await open("9", false, String(issued.id));
    expect(wrapper.findComponent(ApplicationRemarks).exists()).toBe(false);
    await wrapper
      .findAllComponents(Tab)
      .find((tab) => tab.props().value === "application-remarks")!
      .trigger("click");
    await vi.waitFor(() => {
      expect(wrapper.findComponent(ApplicationRemarks).exists()).toBe(true);
    });
    const remarks = wrapper.findComponent(ApplicationRemarks);
    expect(remarks.props()).toMatchObject({
      readonly: true,
      modelValue: { referral_reason: "Historical remarks" },
      printSource: { revision_id: issued.id },
    });
  });

  it("shows audited Auto corrections and opens the rewrite asset editor", async () => {
    const data = fixture();
    const corrected = structuredClone(snapshot);
    corrected.contract_data.vehicles[0]!.make = "Mazda";
    data.revisions.unshift({
      ...data.revisions[0]!,
      id: 13,
      quote_version: 6,
      revision_type: "asset_baseline",
      contract_snapshot: corrected,
    });
    mocks.get.mockResolvedValue(data);
    await open();
    expect(wrapper.text()).toContain("Mazda");
    const moreMenu = wrapper
      .findAllComponents({ name: "Menu" })
      .find((m) =>
        ((m.props("model") as Array<{ items?: Array<{ label?: string }> }>) ?? []).some((g) =>
          (g.items ?? []).some((item) => item.label === "Edit Assets"),
        ),
      )!;
    const editAssetsItem = (
      moreMenu.props("model") as Array<{ items?: Array<{ label?: string; command?: () => void }> }>
    )
      .flatMap((g) => g.items ?? [])
      .find((item) => item.label === "Edit Assets")!;
    editAssetsItem.command!();
    await flushPromises();
    expect(mocks.push).toHaveBeenCalledWith({
      name: "policy-rewrite-auto-assets",
      params: { customerCode: "123456", quoteId: "9" },
    });
  });

  it("shows drafts above transactions only on Policy Information and opens the selected draft", async () => {
    mocks.get.mockResolvedValue({ ...fixture(), version: 8 });
    mocks.cancellations.mockResolvedValue({ version: 8, transactions: [], cancellations: [] });
    mocks.changes.mockResolvedValue({
      version: 8,
      changes: [savedDraft(), { ...savedDraft(), id: 21, status: "withdrawn" }],
    });
    await open("9", false);
    const drafts = wrapper.find('[aria-label="Change Drafts"]');
    const history = wrapper.find('[aria-label="Transaction History"]');
    expect(drafts.findAll("tbody tr")).toHaveLength(1);
    expect(
      drafts.element.compareDocumentPosition(history.element) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(history.findAll("th").at(-1)!.text()).toBe("Version");
    expect(history.text()).not.toContain("Reviewed");
    await drafts.find('button[aria-label="Open change draft 20"]').trigger("click");
    expect(mocks.push).toHaveBeenCalledWith({
      name: "policy-rewrite-auto-changes",
      params: { customerCode: "123456", quoteId: "9" },
      query: { change: "20", action: "edit" },
    });
    for (const value of ["drivers", "vehicles", "financials"]) {
      await wrapper
        .findAllComponents(Tab)
        .find((tab) => tab.props("value") === value)!
        .trigger("click");
      await flushPromises();
      expect(wrapper.find('[aria-label="Transaction History"]').exists()).toBe(false);
      expect(wrapper.find('[aria-label="Change Drafts"]').exists()).toBe(false);
    }
  });

  it("withdraws a draft only after confirmation with its loaded aggregate version", async () => {
    mocks.get.mockResolvedValue({ ...fixture(), version: 8 });
    mocks.cancellations.mockResolvedValue({ version: 8, transactions: [], cancellations: [] });
    const draft = savedDraft();
    mocks.changes.mockResolvedValue({ version: 8, changes: [draft] });
    mocks.command.mockResolvedValue({ version: 9, change: { ...draft, status: "withdrawn" } });
    await open("9", false);
    await wrapper.find('button[aria-label="Withdraw change draft 20"]').trigger("click");
    expect(mocks.command).not.toHaveBeenCalled();
    expect(wrapper.findComponent(Dialog).props("visible")).toBe(true);
    await wrapper
      .findAllComponents(Button)
      .find((button) => button.props("label") === "Withdraw Draft")!
      .trigger("click");
    await flushPromises();
    expect(mocks.command).toHaveBeenCalledExactlyOnceWith("123456", 9, 20, "withdraw", {
      version: 8,
    });
    expect(wrapper.find('[aria-label="Change Drafts"]').text()).toContain(
      "No saved change drafts.",
    );
    expect(wrapper.findComponent(Dialog).props("visible")).toBe(false);
    expect(wrapper.find('[aria-label="Transaction History"]').findAll("tbody tr")).toHaveLength(1);
  });

  it("keeps a conflicting withdrawal visible and requires reload instead of retry", async () => {
    mocks.get.mockResolvedValue({ ...fixture(), version: 8 });
    mocks.cancellations.mockResolvedValue({ version: 8, transactions: [], cancellations: [] });
    mocks.changes.mockResolvedValue({ version: 8, changes: [savedDraft()] });
    mocks.command.mockRejectedValue({
      response: { status: 409, data: { message: "The policy version changed." } },
    });
    await open("9", false);
    await wrapper.find('button[aria-label="Withdraw change draft 20"]').trigger("click");
    const withdraw = wrapper
      .findAllComponents(Button)
      .find((button) => button.props("label") === "Withdraw Draft")!;
    await withdraw.trigger("click");
    await flushPromises();
    expect(wrapper.findComponent(Dialog).props("visible")).toBe(true);
    expect(wrapper.findComponent(Dialog).text()).toContain("The policy version changed.");
    expect(wrapper.find('[aria-label="Change Drafts"]').findAll("tbody tr")).toHaveLength(1);
    expect(withdraw.attributes("disabled")).toBeDefined();
    expect(mocks.command).toHaveBeenCalledTimes(1);
  });

  it("maps revision URLs to page props, including browser back navigation", async () => {
    const { createRouter, createMemoryHistory } =
      await vi.importActual<typeof import("vue-router")>("vue-router");
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        {
          path: "/accounts/:customerCode/policy-rewrite/auto-quotes/:quoteId",
          component: {},
        },
      ],
    });
    const props = routes.find((route) => route.name === "policy-rewrite-auto-detail")!.props;
    if (typeof props !== "function") throw new Error("Expected revision-aware route props.");
    await router.push("/accounts/123456/policy-rewrite/auto-quotes/9?revision=11");
    expect(props(router.currentRoute.value)).toEqual({
      customerCode: "123456",
      quoteId: "9",
      revisionId: "11",
    });
    await router.push("/accounts/123456/policy-rewrite/auto-quotes/9?revision=12");
    const back = new Promise<void>((resolve) => {
      const remove = router.afterEach(() => {
        remove();
        resolve();
      });
    });
    router.back();
    await back;
    expect(props(router.currentRoute.value)).toMatchObject({ revisionId: "11" });
  });
  it("lists issued transactions on Policy Information and keeps historical links", async () => {
    await open("9", false);
    const list = wrapper.find('[aria-label="Transaction History"]');
    expect(wrapper.find("#rewrite-revision").exists()).toBe(false);
    expect(list.findAll("tbody tr")).toHaveLength(1);
    expect(list.text()).not.toContain("Reviewed");
    expect(
      list.element.compareDocumentPosition(wrapper.findComponent(Tab).element) &
        Node.DOCUMENT_POSITION_PRECEDING,
    ).toBeTruthy();
    await list.find('[aria-label="View New Business version 4"]').trigger("click");
    expect(mocks.push).toHaveBeenCalledWith({
      name: "policy-rewrite-auto-detail",
      params: { customerCode: "123456", quoteId: "9" },
      query: { revision: "12" },
    });
    await wrapper.setProps({ revisionId: "11" });
    expect(wrapper.find('[aria-current="page"]').text()).toBe("Reviewed · version 4");
    await wrapper.setProps({ revisionId: undefined });
    expect(wrapper.find('[aria-current="page"]').text()).toBe("Issued · version 4");
    expect(mocks.get).toHaveBeenCalledTimes(1);
  });
  it("opens the requested historical snapshot on initial page load", async () => {
    const data = fixture();
    data.revisions[1]!.contract_snapshot.policy_number = "HISTORICAL";
    mocks.get.mockResolvedValue(data);
    await open("9", false, "11");
    expect(wrapper.find("h2").text()).toBe("HISTORICAL");
    expect(wrapper.find('[aria-current="page"]').text()).toBe("Reviewed · version 4");
  });

  it("shows the requested history columns and recorded opening financials without assigning them to review rows", async () => {
    const data = fixture();
    data.transaction = {
      ...data.transaction!,
      status: "confirmed",
      premium: 0,
      gross_commission: 0,
      statement_month: "2026-12",
    };
    mocks.get.mockResolvedValue(data);
    await open("9", false);
    const history = wrapper.find('[aria-label="Transaction History"]');
    expect(history.findAll("th").map((cell) => cell.text())).toEqual([
      "Effective Date",
      "Type",
      "Premium",
      "Commission",
      "Statement Month",
      "Version",
    ]);
    const rows = history.findAll("tbody tr");
    expect(
      rows[0]!
        .findAll("td")
        .slice(2, -1)
        .map((cell) => cell.text()),
    ).toEqual(["$0.00", "$0.00", "2026-12"]);
    expect(rows).toHaveLength(1);
    expect(rows[0]!.findAll("td").at(-1)!.text()).toBe("4");
    expect(mocks.changes).toHaveBeenCalledExactlyOnceWith("123456", 9);
  });

  it("uses the matching change transaction rather than opening financials for a change revision", async () => {
    const data = fixture();
    const changed = structuredClone(snapshot);
    changed._change = {
      id: 20,
      effective_at: "2027-01-01T15:30",
      premium: "-100.00",
      notes: null,
      source_change_id: null,
    };
    data.revisions.unshift({
      id: 99,
      quote_version: 6,
      revision_type: "change_issue",
      change_status: "issued",
      created_at: "2027-01-01T20:30:00",
      created_by_user_id: 1,
      contract_snapshot: changed,
    });
    mocks.get.mockResolvedValue(data);
    mocks.changes.mockResolvedValue({
      version: 5,
      changes: [
        {
          id: 20,
          status: "issued",
          notes: null,
          issued_at: "2027-01-01T20:30:00",
          bound_at: null,
          transactions: [
            {
              id: 20,
              effective_date: "2027-01-01",
              status: "confirmed",
              transaction_type: "PCH",
              premium: -100,
              gross_commission: -12.5,
              statement_month: "2027-01",
            },
          ],
        },
      ],
    });
    await open("9", false);
    const history = wrapper.find('[aria-label="Transaction History"]');
    const cells = history.find("tbody tr").findAll("td");
    expect(cells[0]!.text()).toBe("Jan 1, 2027 3:30 PM");
    expect(cells[1]!.text()).toContain("Policy Change");
    expect(cells.slice(2, -1).map((cell) => cell.text())).toEqual([
      "-$100.00",
      "-$12.50",
      "2027-01",
    ]);
    expect(history.text()).not.toContain("Toronto");
    expect(mocks.changes).toHaveBeenCalledExactlyOnceWith("123456", 9);
  });

  it("labels the recorded renewal transaction correctly in history", async () => {
    const data = fixture();
    data.transaction!.transaction_type = "RWL";
    mocks.get.mockResolvedValue(data);
    await open("9", false);
    expect(wrapper.find('[aria-label="Transaction History"]').find("tbody tr").text()).toContain(
      "Renewal",
    );
  });

  it("shows every recorded transaction kind with namespaced IDs and honest missing versions", async () => {
    const data = fixture();
    const base = {
      ...data.transaction!,
      status: "confirmed" as const,
      statement_month: "2026-12",
      gross_commission: 0,
    };
    data.transaction = { ...base, premium: 0 };
    const changed = {
      ...savedDraft(),
      status: "issued" as const,
      transactions: (["PCH", "PCH_REV"] as const).map((type, index) => ({
        ...base,
        id: index + 1,
        transaction_type: type,
        premium: index === 0 ? 500 : -500,
        gross_commission: index === 0 ? 62.5 : -62.5,
        reversal_of_id: index === 1 ? 1 : null,
      })),
    };
    const lifecycle = (["XLC", "XLC_REV", "PCH_VOID", "PCH_RESTORE", "ADJ"] as const).map(
      (type, index) => ({
        ...base,
        id: index + 1,
        transaction_type: type,
        cancellation_id: 1,
        original_change_transaction_id: null,
        inverse_of_id: null,
        adjustment_of_id: null,
        reason: null,
        premium: type === "ADJ" ? null : 0,
        gross_commission: type === "ADJ" ? null : 0,
        status: type === "ADJ" ? "pending" : "confirmed",
        statement_month: type === "ADJ" ? null : "2026-12",
      }),
    );
    const original = structuredClone(data);
    mocks.get.mockResolvedValue(data);
    mocks.changes.mockResolvedValue({ version: 5, changes: [changed, savedDraft()] });
    mocks.cancellations.mockResolvedValue({
      version: 5,
      transactions: lifecycle,
      cancellations: [],
    });
    await open("9", false);
    const history = wrapper.find('[aria-label="Transaction History"]');
    const rows = history.findAll("tbody tr");
    expect(rows).toHaveLength(8);
    for (const label of [
      "New Business",
      "Policy Change",
      "Change Reversal",
      "Cancellation",
      "Cancellation Withdrawal",
      "Change Void",
      "Change Restoration",
      "Adjustment",
    ])
      expect(history.text()).toContain(label);
    expect(history.text()).not.toContain("Draft");
    const adjustment = rows.find((row) => row.text().includes("Adjustment"))!;
    expect(
      adjustment
        .findAll("td")
        .slice(2)
        .map((cell) => cell.text()),
    ).toEqual(["-", "-", "-", "-"]);
    expect(adjustment.text()).toContain("Financials pending");
    const opening = rows.find((row) => row.text().includes("New Business"))!;
    expect(opening.findAll("td")[2]!.text()).toBe("$0.00");
    const table = history.findComponent(DataTable);
    expect(new Set(table.props("value")!.map((row: { key: string }) => row.key)).size).toBe(8);
    expect(table.props("dataKey")).toBe("key");
    expect(data).toEqual(original);
  });

  it("does not show a partial ledger from mismatched policy versions", async () => {
    mocks.cancellations.mockResolvedValue({ version: 6, transactions: [], cancellations: [] });
    await open("9", false);
    const history = wrapper.find('[aria-label="Transaction History"]');
    expect(history.text()).toContain("Transaction history could not be loaded consistently");
    expect(history.findComponent(DataTable).props("value")).toEqual([]);
    expect(
      wrapper
        .findAllComponents(Button)
        .some((button) => button.props("label") === "Reload transaction history"),
    ).toBe(true);
    expect(wrapper.find("h2").text()).toBe("RW-AUTO-9");
  });

  it("keeps saved snapshots accessible when change financial history fails to load", async () => {
    const data = fixture();
    data.revisions[0]!.revision_type = "change_issue";
    data.revisions[0]!.change_id = 20;
    data.revisions[0]!.change_status = "issued";
    data.revisions[0]!.contract_snapshot._change = {
      id: 20,
      effective_at: "2027-01-01T12:00",
      premium: null,
      notes: null,
      source_change_id: null,
    };
    mocks.get.mockResolvedValue(data);
    mocks.changes.mockRejectedValue(new Error("Offline"));
    await open("9", false);
    const history = wrapper.find('[aria-label="Transaction History"]');
    expect(history.text()).toContain("Transaction history could not be loaded consistently.");
    expect(history.text()).toContain("History unavailable.");
    expect(wrapper.find("h2").text()).toBe("RW-AUTO-9");
  });
  it.each(["999", "0", "11x", "", ["11", "12"]])(
    "does not substitute another snapshot for invalid revision %s",
    async (revisionId) => {
      await open("9", false, revisionId);
      expect(wrapper.text()).toContain("This saved revision is invalid or unavailable");
      expect(wrapper.find(".snapshot-policy-details").exists()).toBe(false);
      expect(wrapper.find('[aria-current="page"]').exists()).toBe(false);
      expect(wrapper.find('[aria-label="Transaction History"]').exists()).toBe(true);
      await wrapper.setProps({ revisionId: "12" });
      expect(wrapper.find(".snapshot-policy-details").exists()).toBe(true);
      expect(wrapper.text()).not.toContain("This saved revision is invalid or unavailable");
    },
  );
  it("defaults to the latest unreversed issued change without explanatory banners", async () => {
    const data = fixture();
    const changed = structuredClone(snapshot);
    changed._change = {
      id: 20,
      effective_at: "2027-01-01T15:30",
      premium: "-100.00",
      notes: null,
      source_change_id: null,
    };
    changed.contract_data.vehicles[0]!.make = "Toyota";
    data.revisions.unshift({
      id: 99,
      quote_version: 6,
      revision_type: "change_issue",
      change_id: 20,
      change_status: "issued",
      created_at: "2026-11-06T16:00:00",
      created_by_user_id: 1,
      contract_snapshot: changed,
    });
    mocks.get.mockResolvedValue(data);
    mocks.changes.mockResolvedValue({
      version: data.version,
      changes: [
        {
          ...savedDraft(),
          id: 20,
          status: "issued",
          issued_at: "2027-01-01T20:30:00",
          transactions: [
            {
              ...data.transaction!,
              id: 20,
              transaction_type: "PCH",
              effective_date: "2027-01-01",
              premium: -100,
              reversal_of_id: null,
            },
          ],
        },
      ],
    });
    await open();
    expect(wrapper.find('[aria-current="page"]').text()).toBe("Issued change #20 · version 6");
    expect(wrapper.find('[aria-label="Transaction History"]').text()).toContain(
      "Jan 1, 2027 3:30 PM",
    );
    expect(wrapper.text()).not.toContain("Signed quoted change premium");
    expect(wrapper.text()).not.toContain("recorded contract history");
    expect(wrapper.text()).not.toContain("Change financials are managed");
    const button = wrapper
      .findAllComponents(Button)
      .find((item) => item.props().label === "Policy Change")!;
    await button.trigger("click");
    expect(mocks.push).toHaveBeenCalledWith({
      name: "policy-rewrite-auto-changes",
      params: { customerCode: "123456", quoteId: "9" },
      query: { action: "new" },
    });
  });
  it("returns an issued policy to account policies even with financials pending", async () => {
    await open();
    await wrapper.find('button[aria-label="Back to account policies"]').trigger("click");
    expect(mocks.push).toHaveBeenCalledWith("/accounts/123456?tab=policies");
  });
  it("uses compact tabbed snapshot panels, with driver and vehicle rows collapsed until opened", async () => {
    await open("9", false);
    expect(wrapper.findAllComponents(Tab).map((tab) => tab.text())).toEqual([
      "Policy Information",
      "Drivers (1)",
      "Vehicles & Coverages (1)",
      "Financials",
      "Application Remarks",
      "Documents",
    ]);
    expect(wrapper.find(".snapshot-policy-details").exists()).toBe(true);
    expect(wrapper.find(".snapshot-policy-people").exists()).toBe(true);
    expect(wrapper.find(".snapshot-policy-addresses").exists()).toBe(true);
    expect(wrapper.text()).not.toContain("Commission basis at review");
    expect(wrapper.text()).not.toContain("Read-only: names, addresses, coverages and rates");
    expect(wrapper.find('[aria-label="Saved driving history"]').exists()).toBe(false);
    const driversTab = wrapper
      .findAllComponents(Tab)
      .find((tab) => tab.props("value") === "drivers")!;
    await driversTab.trigger("click");
    const drivers = wrapper
      .findAllComponents(DataTable)
      .find((table) => table.props("dataKey") === "member_id")!;
    await drivers.find("button").trigger("click");
    expect(wrapper.find('[aria-label="Saved driving history"]').isVisible()).toBe(true);
    expect(drivers.props("expandedRows")).toEqual({ "7": true });
    await wrapper.setProps({ revisionId: "11" });
    await flushPromises();
    expect(drivers.props("expandedRows")).toEqual({});
    expect(wrapper.find('[aria-label="Saved driving history"]').exists()).toBe(false);
    expect(mocks.finalize).not.toHaveBeenCalled();
  });
  it("defaults to the issued snapshot and displays coverage, driver and financial distinctions", async () => {
    await open();
    expect(mocks.get).toHaveBeenCalledWith("123456", 9);
    expect(wrapper.find('[aria-current="page"]').text()).toBe("Issued · version 4");
    for (const text of [
      "RW-AUTO-9",
      "Saved Insured",
      "Saved Driver",
      "Saved Insurer",
      "10 Saved Street",
      "20 Saved Risk Road",
      "Honda Civic",
      "Business KM (Annual)",
      "Included",
      "Not recorded",
      "$2,000,000.00",
      "$0.00",
      "Dependant care",
      "None",
      "$800 / week",
      "Saved claim",
      "Suspensions",
      "Honda Civic",
      "Finance pending",
      "unknown, not zero",
    ])
      expect(wrapper.text()).toContain(text);
    expect(
      wrapper.findAll("input:not([type=month])").filter((input) => !input.attributes("readonly")),
    ).toHaveLength(0);
    expect(wrapper.text()).not.toContain('{"dependant_care"');
    const vehicleUsage = wrapper.find('[aria-label="Usage"]');
    expect(vehicleUsage.text()).toContain("Business KM (Annual)0 km");
    expect(wrapper.find('[aria-label="Saved lienholder"]').exists()).toBe(false);
    expect(wrapper.text()).not.toContain("OPCF 5A");
    expect(mocks.title).toHaveBeenCalledWith(expect.any(String), "RW-AUTO-9 · Contract");
  });

  it("distinguishes unrecorded driver history from an explicitly saved empty history", async () => {
    const data = fixture();
    delete data.revisions[0].contract_snapshot.contract_data.drivers[0].lapses;
    mocks.get.mockResolvedValue(data);
    await open();
    const history = wrapper.find('[aria-label="Saved driving history"]');
    const panels = history.findAll(".snapshot-white-panel");
    const lapses = panels.find((panel) => panel.find("dt").text() === "Lapses")!;
    const convictions = panels.find((panel) => panel.find("dt").text() === "Convictions")!;
    expect(lapses.find("dd").text()).toBe("-");
    expect(convictions.find("dd").text()).toBe("None");
    expect(data.revisions[0].contract_snapshot.contract_data.drivers[0].lapses).toBeUndefined();
  });

  it("uses only the selected snapshot's nested driver identity when top-level identity is absent", async () => {
    const data = fixture();
    const driver = data.revisions[0].contract_snapshot.contract_data.drivers[0];
    driver.first_name = null;
    driver.last_name = "";
    driver.date_of_birth = null;
    driver.member_snapshot = {
      first_name: "Historical",
      last_name: "Person",
      company_name: null,
      date_of_birth: "1990-04-03",
    };
    const original = structuredClone(data);
    mocks.get.mockResolvedValue(data);
    await open();
    expect(wrapper.findAll("h4").map((heading) => heading.text())).toContain(
      "Historical Person · Driver 1",
    );
    const driverSection = wrapper
      .findAll("section")
      .find((section) => section.text().includes("Drivers & assignments"))!;
    expect(driverSection.text()).toContain("1990-04-03");
    const firstName = driverSection.findAll("dt").find((item) => item.text() === "First name");
    expect(firstName?.element.nextElementSibling?.textContent?.trim()).toBe("Historical");
    expect(data).toEqual(original);
    await wrapper.setProps({ revisionId: "11" });
    await flushPromises();
    await expandSavedRows();
    expect(wrapper.findAll("h4").map((heading) => heading.text())).toContain(
      "Saved Driver · Driver 1",
    );
    expect(mocks.get).toHaveBeenCalledTimes(1);
  });

  it("keeps explicitly saved driver names ahead of nested identity and labels missing names honestly", async () => {
    const data = fixture();
    const driver = data.revisions[0].contract_snapshot.contract_data.drivers[0];
    driver.member_snapshot = {
      first_name: "Other",
      last_name: "Identity",
      company_name: null,
      date_of_birth: null,
    };
    data.revisions[0].contract_snapshot.contract_data.drivers.push({ member_id: 8 });
    mocks.get.mockResolvedValue(data);
    await open();
    const headings = wrapper.findAll("h4").map((heading) => heading.text());
    expect(headings).toContain("Saved Driver · Driver 1");
    expect(headings).toContain("- · Driver 2");
  });

  it("orders driver sections and fields without technical identity duplication", async () => {
    const data = fixture();
    Object.assign(data.revisions[0].contract_snapshot.contract_data.drivers[0], {
      gender: "Female",
      date_of_birth: "1998-07-31",
      marital_status: "Common-law",
      relationship: "Self",
      retired: false,
      occupation: null,
      licence_number: "K2890-05769-85731",
      licence_province: "ON",
      licence_class: "G",
      g1_date: "2015-07-31",
      g2_date: "2016-07-31",
      g_date: "2019-08-08",
      drivers_training: false,
      continuously_insured_since: "2015-07-31",
      current_carrier: null,
      current_company_since: null,
    });
    const original = structuredClone(data);
    mocks.get.mockResolvedValue(data);
    await open();
    const left = wrapper.find(".snapshot-read-columns section:has(h4)");
    expect(left.findAll("h5").map((heading) => heading.text())).toEqual([
      "Identity",
      "Licence Information",
      "Insurance Information",
      "Vehicle assignments",
    ]);
    const identity = wrapper.find('section[aria-label="Identity"]');
    expect(identity.findAll("dt").map((label) => label.text())).toEqual([
      "First name",
      "Last name",
      "Gender",
      "Date of birth",
      "Marital status",
      "Relationship",
      "Retired",
      "Occupation",
    ]);
    expect(identity.findAll("dd").map((value) => value.text())).toEqual([
      "Saved",
      "Driver",
      "Female",
      "1998-07-31",
      "Common-law",
      "Self",
      "No",
      "-",
    ]);
    const licence = wrapper.find('section[aria-label="Licence Information"]');
    expect(licence.findAll("dt").map((label) => label.text())).toEqual([
      "Licence number",
      "Licence province",
      "Licence class",
      "Years licensed",
      "G1 date",
      "G2 date",
      "G date",
      "Drivers training",
    ]);
    expect(licence.findAll("dd").map((value) => value.text())).toEqual([
      "K2890-05769-85731",
      "ON",
      "G",
      "10",
      "2015-07-31",
      "2016-07-31",
      "2019-08-08",
      "No",
    ]);
    expect(left.text()).not.toContain("Member snapshot");
    expect(left.text()).not.toContain("Member id");
    expect(left.text()).not.toContain("Not recorded");
    expect(wrapper.find('[aria-label="Saved driving history"]').text()).not.toContain(
      "Not recorded",
    );
    expect(wrapper.find('section[aria-label="Vehicle assignments"]').text()).toContain(
      "Honda Civic",
    );
    expect(data).toEqual(original);
  });

  it.each([
    ["2026-07-30", "2016-07-31", undefined, "9"],
    ["2026-07-31", "2016-07-31", undefined, "10"],
    ["2026-07-31", "2016-07-31", 0, "0"],
    ["2026-07-31", "2016-07-31", 12, "12"],
    ["2026-07-31", "2027-07-31", undefined, "-"],
    ["2026-07-31", "2016-02-31", undefined, "-"],
    ["2026-07-31", undefined, undefined, "-"],
  ] as const)(
    "uses saved or G2-derived licensed years for effective %s / G2 %s / recorded %s",
    async (effective, g2, recorded, expected) => {
      const data = fixture();
      const saved = data.revisions[0].contract_snapshot;
      saved.start_date = effective;
      if (g2 === undefined) delete saved.contract_data.drivers[0].g2_date;
      else saved.contract_data.drivers[0].g2_date = g2;
      if (recorded === undefined) delete saved.contract_data.drivers[0].years_licensed;
      else saved.contract_data.drivers[0].years_licensed = recorded;
      mocks.get.mockResolvedValue(data);
      await open();
      const row = wrapper
        .find('section[aria-label="Licence Information"]')
        .findAll("dt")
        .find((label) => label.text() === "Years licensed")!;
      expect(row.element.nextElementSibling?.textContent?.trim()).toBe(expected);
      expect(saved.contract_data.drivers[0].years_licensed).toBe(recorded);
    },
  );

  it("formats claim payments as currency without converting zero or unknown to another value", async () => {
    await open();
    const payments = wrapper.findAll("dt").find((item) => item.text() === "Payments");
    expect(payments?.element.nextElementSibling?.textContent).toContain("$0.00");
  });

  it("offers explicit historic review selection without conflating it with issue", async () => {
    await open();
    await wrapper.setProps({ revisionId: "11" });
    await flushPromises();
    expect(wrapper.text()).toContain("You are viewing a review, not the issued revision");
    expect(wrapper.text()).not.toContain("Reviewed contract · Quote version 4");
    expect(mocks.get).toHaveBeenCalledTimes(1);
  });

  describe("Saved snapshot field presentation", () => {
    it.each([
      ["med_rehab_upgrade", "1m", "$1,000,000 all injuries"],
      ["med_rehab_upgrade", "130k", "$130,000 non-catastrophic"],
      ["med_rehab_upgrade", "none", "None"],
      ["caregiver", "250_50", "$250 / week (+ $50 per dependant)"],
      ["caregiver_condition", "catastrophic_only", "Catastrophic only"],
      ["housekeeping_condition", "impairment", "All impairment"],
      ["income_replacement", "1000", "$1,000 / week"],
      ["non_earner", "185", "$185 / week"],
      ["housekeeping", "100", "$100 / week"],
      ["dependant_care", "150", "$75 first + $25 additional dependant (up to $150 / week)"],
      ["death_benefit", "25k_10k", "$25,000 / $10,000"],
      ["death_benefit", "50k_20k", "$50,000 / $20,000"],
      ["funeral", "6000", "$6,000"],
      ["lost_education", "15k", "$15,000"],
      ["dependant_care", "none", "None"],
      ["housekeeping", null, "Not recorded"],
      ["indexation", false, "No"],
      ["visitors_expenses", true, "Yes"],
      ["med_rehab_upgrade", "historic_custom_code", "historic_custom_code"],
    ])("displays benefit %s=%s without normalizing stored values", (key, value, expected) => {
      wrapper = mount(RewriteSnapshotFields, {
        props: { value: { [key]: value }, context: "benefits" },
      });
      expect(wrapper.find("dd").text()).toBe(expected);
    });

    it.each([
      ["rate", "0.1250", "12.5%"],
      ["rate", "0", "0%"],
      ["rate", null, "Not recorded"],
      ["rate", "unknown", "unknown"],
      ["percentage", "65.00", "65%"],
      ["percentage", 0, "0%"],
    ])("formats %s=%s using the stored unit", (key, value, expected) => {
      wrapper = mount(RewriteSnapshotFields, { props: { value: { [key]: value } } });
      expect(wrapper.find("dd").text()).toBe(expected);
    });
  });

  it("warns when a saved review is older than the current quote version", async () => {
    const data = fixture();
    data.status = "quote";
    data.revisions = data.revisions.filter((row) => row.revision_type === "review");
    data.transaction = null;
    mocks.get.mockResolvedValue(data);
    await open();
    expect(wrapper.text()).toContain("Historical review");
    expect(wrapper.text()).not.toContain("Issued new-business transaction");
  });

  it("never substitutes current addresses when older snapshots lack resolved addresses", async () => {
    const data = fixture();
    delete data.revisions[0].contract_snapshot.resolved_addresses;
    mocks.get.mockResolvedValue(data);
    await open();
    expect(wrapper.text()).toContain("Current Account addresses are not substituted");
    expect(wrapper.text()).not.toContain("10 Saved Street");
  });

  it("preserves free-text notes and handles unknown premium independently from zero", async () => {
    const data = fixture();
    data.revisions[0].contract_snapshot.premium = null;
    data.revisions[0].contract_snapshot.contract_data.vehicles[0].coverages[3].notes =
      "{Not structured benefits";
    mocks.get.mockResolvedValue(data);
    await open();
    expect(wrapper.text()).toContain("Unknown");
    expect(wrapper.text()).toContain("{Not structured benefits");
  });

  it("shows confirmed zero commissions without the finance-pending warning", async () => {
    const data = fixture();
    data.transaction = {
      ...data.transaction!,
      status: "confirmed",
      statement_month: "2026-12",
      gross_commission: 0,
      brokerage_amount: 0,
      branch_amount: 0,
      agent_amount: 0,
    };
    mocks.get.mockResolvedValue(data);
    await open();
    expect(wrapper.text()).not.toContain("Finance pending");
    expect(wrapper.text()).toContain("confirmed");
    expect(wrapper.text()).toContain("2026-12");
    expect(wrapper.find("form").exists()).toBe(false);
    expect(wrapper.text()).toContain("Use Edit transactions to correct the statement month");
    expect(mocks.finalize).not.toHaveBeenCalled();
  });

  it("finalizes with the loaded version without changing the saved revision or fetching live data", async () => {
    const data = fixture();
    const transaction = {
      ...data.transaction!,
      status: "confirmed" as const,
      statement_month: "2026-11",
      gross_commission: 0,
      brokerage_amount: 0,
      branch_amount: 0,
      agent_amount: 0,
    };
    mocks.finalize.mockResolvedValue({ quote_id: 9, version: 6, transaction });
    await open();
    await wrapper.setProps({ revisionId: "11" });
    await flushPromises();
    await showFinancials();
    const before = structuredClone(data.revisions);
    const button = wrapper
      .findAllComponents(Button)
      .find((item) => item.props("label") === "Finalize financials")!;
    expect(button.attributes("disabled")).toBeDefined();
    await wrapper.find("input[type=month]").setValue("2026-11");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(mocks.finalize).toHaveBeenCalledExactlyOnceWith("123456", 9, {
      version: 5,
      statement_month: "2026-11",
    });
    expect(wrapper.text()).toContain("Financials finalized. The issued contract is unchanged.");
    expect(wrapper.text()).not.toContain("Finance pending");
    expect(wrapper.find("form").exists()).toBe(false);
    expect(wrapper.find('[aria-current="page"]').text()).toBe("Reviewed · version 4");
    expect(data.revisions).toEqual(before);
    expect(mocks.get).toHaveBeenCalledTimes(1);
  });

  it("retains the month after a failure and allows an explicit same-version retry", async () => {
    mocks.finalize.mockRejectedValue({
      response: { status: 500, data: { message: "Financial calculation failed." } },
    });
    await open();
    await showFinancials();
    await wrapper.find("input[type=month]").setValue("2026-11");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    await vi.waitFor(() => expect(wrapper.text()).toContain("Financial calculation failed."));
    expect(wrapper.find<HTMLInputElement>("input[type=month]").element.value).toBe("2026-11");
    expect(wrapper.find("input[type=month]").attributes("disabled")).toBeUndefined();
    expect(mocks.get).toHaveBeenCalledTimes(1);
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(mocks.finalize).toHaveBeenCalledTimes(2);
    expect(mocks.finalize.mock.calls[1][2]).toEqual({ version: 5, statement_month: "2026-11" });
  });

  it("blocks retries after a conflict until an explicit reload and review", async () => {
    mocks.finalize.mockRejectedValue({
      response: {
        status: 409,
        data: { message: "The record changed. Reload and review before retrying." },
      },
    });
    await open();
    await showFinancials();
    await wrapper.find("input[type=month]").setValue("2026-11");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(wrapper.find("input[type=month]").attributes("disabled")).toBeDefined();
    expect(wrapper.find<HTMLInputElement>("input[type=month]").element.value).toBe("2026-11");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(mocks.finalize).toHaveBeenCalledTimes(1);
    expect(mocks.get).toHaveBeenCalledTimes(1);
    mocks.get.mockResolvedValue({ ...fixture(), version: 6 });
    await wrapper
      .findAllComponents(Button)
      .find((item) => item.props("label") === "Reload and review")!
      .trigger("click");
    await flushPromises();
    expect(mocks.get).toHaveBeenCalledTimes(2);
    expect(wrapper.find<HTMLInputElement>("input[type=month]").element.value).toBe("");
    expect(mocks.finalize).toHaveBeenCalledTimes(1);
  });

  it("rejects a missing month without a request", async () => {
    await open();
    await showFinancials();
    await wrapper.find("form").trigger("submit");
    expect(wrapper.text()).toContain("Enter a statement month in YYYY-MM format.");
    expect(mocks.finalize).not.toHaveBeenCalled();
  });

  it("prevents duplicate submissions while finalization is in progress", async () => {
    mocks.finalize.mockReturnValue(new Promise(() => {}));
    await open();
    await showFinancials();
    await wrapper.find("input[type=month]").setValue("2026-11");
    await wrapper.find("form").trigger("submit");
    await wrapper.find("form").trigger("submit");
    expect(mocks.finalize).toHaveBeenCalledTimes(1);
    expect(wrapper.find("input[type=month]").attributes("disabled")).toBeDefined();
    expect(
      wrapper
        .findAllComponents(Button)
        .find((item) => item.props("label") === "Finalize financials")!
        .props("loading"),
    ).toBe(true);
  });

  it("provides an explicit empty review state and back navigation", async () => {
    mocks.get.mockResolvedValue({ ...fixture(), status: "quote", revisions: [] });
    await open();
    expect(wrapper.text()).toContain("No reviewed snapshot yet");
    await wrapper.findComponent(Button).trigger("click");
    expect(mocks.push).toHaveBeenCalledWith("/accounts/123456?tab=quotes");
    await wrapper
      .findAllComponents(Button)
      .find((item) => item.props("label") === "Edit quote")!
      .trigger("click");
    expect(mocks.push).toHaveBeenLastCalledWith(
      expect.objectContaining({
        name: "policy-rewrite-auto-quote-edit",
        params: { customerCode: "123456", quoteId: expect.anything() },
      }),
    );
  });

  it("reports missing issued records rather than reconstructing them", async () => {
    const data = fixture();
    data.revisions = [data.revisions[1]];
    data.transaction = null;
    mocks.get.mockResolvedValue(data);
    await open();
    expect(wrapper.text()).toContain("The issued snapshot is missing");
    expect(wrapper.text()).toContain("The issued financial transaction is missing");
    expect(wrapper.find("form").exists()).toBe(false);
  });

  it("shows a read error and supports explicit retry without an empty policy", async () => {
    mocks.get.mockRejectedValueOnce({ response: { data: { message: "Account not found." } } });
    await open();
    expect(wrapper.text()).toContain("Account not found.");
    expect(wrapper.text()).not.toContain("Saved Insurer");
    await wrapper
      .findAllComponents(Button)
      .find((button) => button.props("label") === "Retry")!
      .trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("Saved Insurer");
  });

  it("rejects invalid IDs without a request and owns its account-scoped route", async () => {
    await open("bad");
    expect(mocks.get).not.toHaveBeenCalled();
    expect(wrapper.text()).toContain("This policy link is invalid");
    const route = routes.find((route) => route.name === "policy-rewrite-auto-detail")!;
    expect(typeof route.props).toBe("function");
  });
});

describe("Rewrite documents tab", () => {
  const tabValues = () => wrapper.findAllComponents(Tab).map((tab) => tab.props("value"));

  it("offers Documents on an issued policy and mounts the panel only once it is opened", async () => {
    await open("9", false);
    expect(tabValues()).toContain("documents");
    expect(wrapper.findComponent(RewritePolicyDocumentsPanel).exists()).toBe(false);

    await wrapper
      .findAllComponents(Tab)
      .find((tab) => tab.props("value") === "documents")!
      .trigger("click");
    await flushPromises();

    const panel = wrapper.findComponent(RewritePolicyDocumentsPanel);
    expect(panel.exists()).toBe(true);
    expect(panel.props()).toMatchObject({
      customerCode: "123456",
      quoteId: 9,
      contractType: "auto",
      lineOfBusinessId: 2,
      refreshKey: 0,
    });
    expect(wrapper.find('header [aria-label="Documents menu"]').exists()).toBe(true);
    const docsMenu = wrapper
      .findComponent(RewriteDocumentActions)
      .findComponent({ name: "Menu" });
    const docsItems = (
      docsMenu.props("model") as Array<{ items?: Array<{ label?: string }> }>
    ).flatMap((g) => g.items ?? []);
    expect(docsItems.map((item) => item.label)).toEqual(
      expect.arrayContaining(["Pink Slips / Liability Slips", "Generate Document"]),
    );
    wrapper.findComponent(RewriteDocumentActions).vm.$emit("generated", { id: 77 });
    await flushPromises();
    expect((panel.props() as { refreshKey: number }).refreshKey).toBe(1);
    expect(wrapper.find('[aria-label="Transaction History"]').exists()).toBe(false);
    expect(wrapper.find('[aria-label="Change Drafts"]').exists()).toBe(false);
  });

  it("consolidates issued header actions into Policy Change, Documents menu, and More menu with clickable Finance pending pill", async () => {
    await open("9", false);
    const header = wrapper.find("header");
    expect(
      wrapper
        .findAllComponents(Button)
        .some(
          (button) =>
            header.element.contains(button.element) && button.props("label") === "Policy Change",
        ),
    ).toBe(true);
    expect(header.find('[aria-label="Documents menu"]').exists()).toBe(true);
    expect(header.find('[aria-label="More policy actions"]').exists()).toBe(true);
    expect(
      wrapper
        .findAllComponents(Button)
        .some(
          (button) =>
            header.element.contains(button.element) && button.props("label") === "View financials",
        ),
    ).toBe(false);

    const moreMenu = wrapper
      .findAllComponents({ name: "Menu" })
      .find((m) =>
        ((m.props("model") as Array<{ items?: Array<{ label?: string }> }>) ?? []).some((g) =>
          (g.items ?? []).some((item) => item.label === "Edit Assets"),
        ),
      )!;
    const moreLabels = (
      moreMenu.props("model") as Array<{ items?: Array<{ label?: string }> }>
    )
      .flatMap((g) => g.items ?? [])
      .map((item) => item.label);
    expect(moreLabels).toEqual(
      expect.arrayContaining([
        "Cancel / Manage Lifecycle",
        "Edit Policy Number",
        "Edit Transactions",
        "Edit Assets",
      ]),
    );

    const financePill = header.find('[aria-label="Finance pending — open Financials tab"]');
    expect(financePill.exists()).toBe(true);
    await financePill.trigger("click");
    await flushPromises();
    expect(wrapper.find("section[aria-label='Issued new-business financials']").isVisible()).toBe(
      true,
    );
  });

  it("does not offer Documents before the policy is issued", async () => {
    mocks.get.mockResolvedValue({
      ...fixture(),
      status: "quote",
      issued_at: null,
      transaction: null,
    });
    await open("9", false);

    expect(tabValues()).toContain("policy-information");
    expect(tabValues()).not.toContain("documents");
  });
});
