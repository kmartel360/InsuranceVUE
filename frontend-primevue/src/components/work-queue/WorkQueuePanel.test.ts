import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vite-plus/test";
import PrimeVue from "primevue/config";
import ToastService from "primevue/toastservice";
import WorkQueuePanel from "@/components/work-queue/WorkQueuePanel.vue";
import { policyRewriteApi } from "@/services/policyRewriteApi";
import { workQueueApi, type WorkQueueResponse } from "@/services/workQueueApi";
import { policyRewriteRenewalsApi } from "@/services/policyRewriteRenewalsApi";
import { prospectsApi } from "@/services/prospectsApi";

const pushMock = vi.fn();

vi.mock("@/stores/auth", () => ({
  useAuthStore: () => ({
    user: { id: 1 },
    canManageOwned: () => true,
    hasPermission: () => true,
  }),
}));

vi.mock("vue-router", () => ({
  useRouter: () => ({ push: pushMock }),
  RouterLink: {
    props: ["to"],
    template: '<a :href="typeof to === \'string\' ? to : \'#\'"><slot /></a>',
  },
}));

vi.mock("@/components/CloseActivityDialog.vue", () => ({
  default: {
    name: "CloseActivityDialog",
    props: ["visible", "activity"],
    emits: ["update:visible", "closed"],
    template: '<div data-testid="close-activity-dialog" :data-visible="visible" />',
  },
}));

vi.mock("@/modules/policy-rewrite/components/RewritePolicyActionDialog.vue", () => ({
  default: {
    name: "RewritePolicyActionDialog",
    props: ["policy", "customerCode", "action"],
    emits: ["close", "saved", "renewed"],
    template:
      '<div data-testid="work-queue-renew-dialog" :data-policy-id="policy.id" :data-action="action">' +
      '<button type="button" data-testid="complete-queue-renewal" @click="$emit(\'renewed\', { ...policy, id: 77 }); $emit(\'saved\'); $emit(\'close\')">Complete</button>' +
      "</div>",
  },
}));

const sampleResponse: WorkQueueResponse = {
  as_of: "2026-11-25",
  rules: {
    renewal_window_days: 20,
    pending_financial_overdue_days: 30,
    x_date_window_days: 45,
  },
  counts: {
    total: 4,
    overdue: 2,
    due_soon: 2,
    open: 0,
    by_kind: {
      pending_financial: 1,
      activity: 1,
      renewal: 1,
      x_date: 1,
    },
  },
  items: [
    {
      id: "pending_financial:primary:1",
      kind: "pending_financial",
      urgency: "overdue",
      due_date: "2026-10-10",
      days_delta: -46,
      title: "Policy Change (PCH) — Financials Pending",
      subtitle: "POL-100 · Auto · Aviva",
      customer_code: "100001",
      client_name: "Alice Smith",
      policy_number: "POL-100",
      quote_id: 10,
      coverage_type: "auto",
      contract_type: "auto",
      meta: {
        ledger: "primary",
        transaction_id: 1,
        transaction_type: "PCH",
        effective_date: "2026-10-10",
        premium: null,
        change_id: 4,
        cancellation_id: null,
        days_pending: 46,
      },
    },
    {
      id: "activity:5",
      kind: "activity",
      urgency: "overdue",
      due_date: "2026-11-20",
      days_delta: -5,
      title: "Send pink slip",
      subtitle: "Manual · Priority: High",
      customer_code: "100002",
      client_name: "Bob Jones",
      policy_number: null,
      quote_id: null,
      coverage_type: null,
      contract_type: null,
      meta: {
        activity_id: 5,
        activity_type: "manual",
        priority: "high",
        status: "open",
        follow_up_date: "2026-11-20",
        description: null,
        unscheduled: false,
      },
    },
    {
      id: "renewal:22",
      kind: "renewal",
      urgency: "due_soon",
      due_date: "2026-12-08",
      days_delta: 13,
      title: "Renewal — POL-200",
      subtitle: "Personal Auto · Intact",
      customer_code: "100003",
      client_name: "Carol White",
      policy_number: "POL-200",
      quote_id: 22,
      coverage_type: "auto",
      contract_type: "auto",
      meta: {
        quote_id: 22,
        version: 3,
        renewal_status: "pending",
        expiry_date: "2026-12-08",
        line_of_business: "Personal Auto",
        insurance_company: "Intact",
        premium: 1800,
        at_risk_commission: 144,
      },
    },
    {
      id: "x_date:30",
      kind: "x_date",
      urgency: "due_soon",
      due_date: "2026-12-02",
      days_delta: 7,
      title: "X-Date — Home",
      subtitle: "Economical · Prospect",
      customer_code: "100004",
      client_name: "Dan Green",
      policy_number: null,
      quote_id: 30,
      coverage_type: "home",
      contract_type: "home",
      meta: {
        quote_id: 30,
        version: 1,
        start_date: "2026-12-02",
        days_remaining: 7,
        line_of_business: "Home",
        insurance_company: "Economical",
        premium: 1100,
        prospect_status: "prospect",
        do_not_solicit: false,
      },
    },
  ],
};

function mountPanel(props?: { initialFilter?: "all" | "overdue" | "pending_financial" }) {
  return mount(WorkQueuePanel, {
    ...(props ? { props } : {}),
    global: {
      plugins: [PrimeVue, ToastService],
      stubs: {
        RouterLink: {
          props: ["to"],
          template: '<a :href="typeof to === \'string\' ? to : \'#\'"><slot /></a>',
        },
        Select: {
          props: ["modelValue", "options", "disabled"],
          emits: ["change"],
          template:
            '<select data-testid="renewal-status-select" :value="modelValue" :disabled="disabled" @change="$emit(\'change\', { value: $event.target.value })"><option v-for="o in options" :key="o.value" :value="o.value">{{ o.label }}</option></select>',
        },
      },
    },
  });
}

describe("WorkQueuePanel", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    pushMock.mockReset();
  });

  it("renders grouped Needs Attention and Upcoming sections and filters by category", async () => {
    vi.spyOn(workQueueApi, "get").mockResolvedValue(sampleResponse);

    const wrapper = mountPanel();
    await flushPromises();

    expect(wrapper.text()).toContain("Needs Attention");
    expect(wrapper.text()).toContain("Upcoming & Open");
    expect(wrapper.text()).toContain("Alice Smith");
    expect(wrapper.text()).toContain("46d pending");
    expect(wrapper.text()).toContain("Carol White");

    // Click Pending Financials filter pill
    const pill = wrapper
      .findAll("button")
      .find((b) => b.text().includes("Pending Financials"));
    expect(pill).toBeDefined();
    await pill!.trigger("click");

    expect(wrapper.text()).toContain("Alice Smith");
    expect(wrapper.text()).not.toContain("Carol White");
    expect(wrapper.emitted("filter-change")?.[0]).toEqual(["pending_financial"]);
  });

  it("navigates to change page on Confirm Financials and emits edit-activity for activities", async () => {
    vi.spyOn(workQueueApi, "get").mockResolvedValue(sampleResponse);
    vi.spyOn(policyRewriteRenewalsApi, "updateStatus").mockResolvedValue({
      id: 22,
      version: 4,
      renewal_status: "contacted",
    });

    const wrapper = mountPanel();
    await flushPromises();

    const confirmBtn = wrapper
      .findAll("button")
      .find((b) => b.text().includes("Confirm Financials"));
    expect(confirmBtn).toBeDefined();
    await confirmBtn!.trigger("click");

    expect(pushMock).toHaveBeenCalledWith({
      name: "policy-rewrite-auto-changes",
      params: { customerCode: "100001", quoteId: 10 },
      query: { change: "4" },
    });

    const editBtn = wrapper.find('button[aria-label="Edit activity"]');
    await editBtn.trigger("click");
    expect(wrapper.emitted("edit-activity")?.[0]).toEqual([5]);
  });

  it("shows an error banner when loading fails", async () => {
    vi.spyOn(workQueueApi, "get").mockRejectedValue(new Error("boom"));

    const wrapper = mountPanel();
    await flushPromises();

    expect(wrapper.text()).toContain("Unable to load work queue.");
  });

  it("defers or ignores x-dates inline and reloads the queue", async () => {
    const getSpy = vi.spyOn(workQueueApi, "get").mockResolvedValue(sampleResponse);
    const actSpy = vi.spyOn(prospectsApi, "actOnXDate").mockResolvedValue({
      id: 30,
      version: 2,
      action: "next_year",
      x_date: "2027-12-02",
      x_date_follow_up_date: "2027-12-02",
      x_date_dismissed_at: null,
    });

    const wrapper = mountPanel();
    await flushPromises();

    const nextYearBtn = wrapper.findAll("button").find((b) => b.text().includes("Next Year"));
    expect(nextYearBtn).toBeDefined();
    await nextYearBtn!.trigger("click");
    await flushPromises();

    expect(actSpy).toHaveBeenCalledWith(30, { version: 1, action: "next_year" });
    expect(getSpy).toHaveBeenCalledTimes(2);

    const ignoreBtn = wrapper.findAll("button").find((b) => b.text().includes("Ignore"));
    expect(ignoreBtn).toBeDefined();
    await ignoreBtn!.trigger("click");
    await flushPromises();

    expect(actSpy).toHaveBeenCalledWith(30, { version: 1, action: "ignore" });
    expect(getSpy).toHaveBeenCalledTimes(3);
  });

  it("opens the inline renewal dialog from the queue and refreshes after renewing", async () => {
    const getSpy = vi.spyOn(workQueueApi, "get").mockResolvedValue(sampleResponse);
    const quoteSpy = vi.spyOn(policyRewriteApi, "getQuote").mockResolvedValue({
      id: 22,
      version: 3,
      client_customer_code: "100003",
      status: "issued",
      recorded_status: "issued",
      policy_number: "POL-200",
      coverage_type: "home",
      contract_type: "home",
      start_date: "2025-12-08",
      expiry_date: "2026-12-08",
      premium: 1800,
    } as never);

    const wrapper = mountPanel();
    await flushPromises();

    const renewBtn = wrapper.findAll("button").find((b) => b.text().trim() === "Renew");
    expect(renewBtn).toBeDefined();
    await renewBtn!.trigger("click");
    await flushPromises();

    expect(quoteSpy).toHaveBeenCalledWith("100003", 22);
    expect(wrapper.find('[data-testid="work-queue-renew-dialog"]').exists()).toBe(true);

    await wrapper.find('[data-testid="complete-queue-renewal"]').trigger("click");
    await flushPromises();

    expect(getSpy).toHaveBeenCalledTimes(2);
    expect(wrapper.find('[data-testid="work-queue-renew-dialog"]').exists()).toBe(false);
  });
});
