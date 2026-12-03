import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vite-plus/test";
import PrimeVue from "primevue/config";
import ToastService from "primevue/toastservice";
import { VueDraggable } from "vue-draggable-plus";
import DashboardDeskView from "@/components/dashboard/desk/DashboardDeskView.vue";
import { dashboardDeskApi, type DeskDashboardSummary } from "@/services/dashboardDeskApi";
import { googleCalendarApi } from "@/services/googleCalendarApi";

vi.mock("vue-router", () => ({
  useRouter: () => ({ push: vi.fn() }),
  RouterLink: {
    props: ["to"],
    template: '<a :href="typeof to === \'string\' ? to : \'#\'"><slot /></a>',
  },
}));

vi.mock("vue3-apexcharts", () => ({
  default: { name: "ApexChart", template: '<div data-testid="apex-sparkline" />' },
}));

vi.mock("@/components/accounts/ClientFormDialog.vue", () => ({
  default: { name: "ClientFormDialog", template: "<div />" },
}));
vi.mock("@/components/ActivityDialog.vue", () => ({
  default: { name: "ActivityDialog", template: "<div />" },
}));
vi.mock("@/components/CloseActivityDialog.vue", () => ({
  default: { name: "CloseActivityDialog", template: "<div />" },
}));
vi.mock("@/components/calendar/GoogleEventDialog.vue", () => ({
  default: { name: "GoogleEventDialog", template: "<div />" },
}));

function localTodayIso(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

const sampleSummary: DeskDashboardSummary = {
  as_of: localTodayIso(),
  kpis: {
    needs_attention: 1,
    pending_financials: 1,
    open_activities: 1,
    renewals_20d: 1,
    x_dates: 0,
    active_policies: 42,
    total_policies: 60,
    active_premium: 125000,
    active_commission: 11250,
  },
  work_queue: {
    as_of: localTodayIso(),
    rules: {
      renewal_window_days: 20,
      pending_financial_overdue_days: 30,
      x_date_window_days: 45,
    },
    counts: {
      total: 3,
      overdue: 1,
      due_soon: 2,
      open: 0,
      by_kind: {
        pending_financial: 1,
        activity: 1,
        renewal: 1,
        x_date: 0,
      },
    },
    items: [
      {
        id: "pending_financial:primary:1",
        kind: "pending_financial",
        urgency: "overdue",
        due_date: "2026-10-01",
        days_delta: -56,
        title: "Policy Change (PCH) — Financials Pending",
        subtitle: "AUTO-1 · Auto · Aviva",
        customer_code: "100001",
        client_name: "Alice Smith",
        policy_number: "AUTO-1",
        quote_id: 10,
        coverage_type: "auto",
        contract_type: "auto",
        meta: {
          ledger: "primary",
          transaction_id: 1,
          transaction_type: "PCH",
          effective_date: "2026-10-01",
          premium: null,
          change_id: 5,
          cancellation_id: null,
          days_pending: 56,
        },
      },
      {
        id: "activity:9",
        kind: "activity",
        urgency: "due_soon",
        due_date: localTodayIso(),
        days_delta: 0,
        title: "Call underwriter",
        subtitle: "Manual · Priority: High",
        customer_code: null,
        client_name: null,
        policy_number: null,
        quote_id: null,
        coverage_type: null,
        contract_type: null,
        meta: {
          activity_id: 9,
          activity_type: "manual",
          priority: "high",
          status: "open",
          follow_up_date: localTodayIso(),
          description: null,
          unscheduled: false,
          google_event_id: null,
        },
      },
      {
        id: "renewal:15",
        kind: "renewal",
        urgency: "due_soon",
        due_date: "2026-12-10",
        days_delta: 14,
        title: "Renewal — HOME-9",
        subtitle: "Home · Intact",
        customer_code: "100002",
        client_name: "Bob Jones",
        policy_number: "HOME-9",
        quote_id: 15,
        coverage_type: "home",
        contract_type: "home",
        meta: {
          quote_id: 15,
          version: 2,
          renewal_status: "pending",
          expiry_date: "2026-12-10",
          line_of_business: "Home",
          insurance_company: "Intact",
          premium: 2000,
          at_risk_commission: 180,
        },
      },
    ],
  },
  earnings: {
    current_month: {
      statement_month: "2026-11",
      new_business_premium: 15000,
      new_business_commission: 1400,
      renewal_premium: 25000,
      renewal_commission: 2100,
      total_premium: 40000,
      total_commission: 3500,
      adjustment: 0,
      adjusted_commission: 3500,
    },
    ytd: {
      new_business_commission: 12000,
      renewal_commission: 20000,
      total_commission: 32000,
      adjustment: 0,
      new_business_premium: 150000,
      renewal_premium: 250000,
      total_premium: 400000,
      prev_total_commission: 28000,
      prev_total_premium: 360000,
      months_label: "Jan–Nov",
      next_payment_label: "Dec 2026",
      next_payment_commission: 3500,
      next_payment_adjustment: 0,
    },
    trend: [
      { month: "2026-06", label: "Jun", commission: 2800 },
      { month: "2026-07", label: "Jul", commission: 3100 },
    ],
  },
  renewal_pulse: {
    month: "2026-11",
    total_count: 10,
    total_premium: 22000,
    at_risk_commission: 1900,
    statuses: [
      { status: "pending", count: 4, total_premium: 9000 },
      { status: "contacted", count: 2, total_premium: 4000 },
      { status: "quoted", count: 1, total_premium: 2000 },
      { status: "renewed", count: 3, total_premium: 7000 },
      { status: "lost", count: 0, total_premium: 0 },
      { status: "non_renewed", count: 0, total_premium: 0 },
    ],
    next_month: {
      month: "2026-12",
      label: "Dec 2026",
      count: 14,
      total_premium: 32000,
      at_risk_commission: 2800,
    },
    retention_90d: {
      rate: 92.5,
      renewed: 37,
      lost: 2,
      non_renewed: 1,
      total_decided: 40,
    },
  },
  work_in_progress: {
    total_quotes: 2,
    total_draft_changes: 1,
    total_quoted_premium: 4800,
    quotes: [
      {
        id: 40,
        customer_code: "100009",
        client_name: "Diana Prince",
        is_prospect: true,
        policy_number: null,
        line_of_business: "Personal Auto",
        insurance_company: "Aviva",
        coverage_type: "auto",
        contract_type: "auto",
        premium: 2400,
        start_date: "2026-12-15",
        days_open: 4,
      },
    ],
    draft_changes: [
      {
        id: 7,
        quote_id: 10,
        customer_code: "100001",
        client_name: "Alice Smith",
        policy_number: "AUTO-1",
        line_of_business: "Personal Auto",
        coverage_type: "auto",
        contract_type: "auto",
        effective_date: "2026-11-28",
        premium: null,
        days_open: 1,
      },
    ],
  },
  commission_watch: {
    months: [
      {
        statement_month: "2026-10",
        payment_month: "2026-11",
        statement_label: "Oct 2026",
        payment_label: "Nov 2026",
        total_count: 34,
        reconciled_count: 12,
        unreconciled_count: 22,
        total_commission: 9120,
        unreconciled_commission: 6729,
      },
    ],
    latest_unreconciled_count: 22,
    latest_unreconciled_commission: 6729,
    latest_payment_month: "2026-11",
    latest_payment_label: "Nov 2026",
    total_unreconciled_count: 22,
    total_unreconciled_commission: 6729,
  },
  recent_activity: [
    {
      id: "primary:99",
      ledger: "primary",
      transaction_type: "NBS",
      status: "confirmed",
      effective_date: "2026-11-24",
      created_at: "2026-11-24T15:00:00Z",
      premium: 1850,
      agent_commission: 165,
      customer_code: "100005",
      client_name: "Evan Wright",
      policy_number: "AUTO-99",
      quote_id: 99,
      change_id: null,
      coverage_type: "auto",
      contract_type: "auto",
      line_of_business: "Personal Auto",
    },
  ],
  cross_sell: {
    total_count: 1,
    items: [
      {
        customer_code: "100006",
        client_name: "Fiona Brooks",
        has_line: "Auto",
        missing_line: "Home",
        policy_count: 1,
        total_premium: 2600,
        next_expiry_date: "2026-12-20",
        days_to_renewal: 24,
      },
    ],
  },
  book_breakdown: {
    by_lob: [{ name: "Personal Auto", policy_count: 25, total_premium: 75000 }],
    by_insurer: [{ name: "Aviva", policy_count: 20, total_premium: 62000 }],
  },
  book_snapshot: {
    total_premium: 125000,
    total_commission: 11250,
    active_policies: 42,
    active_clients: 28,
    company_count: 4,
    avg_premium_per_policy: 2976.19,
    policies_per_client: 1.5,
    personal: {
      count: 34,
      premium: 95000,
      commission: 8500,
      unique_accounts: 22,
      premium_pct: 76.0,
    },
    commercial: {
      count: 8,
      premium: 30000,
      commission: 2750,
      unique_accounts: 6,
      premium_pct: 24.0,
    },
  },
  top_accounts: {
    all: [
      {
        customer_code: "200001",
        client_name: "Rideau Valley Mechanical",
        segment: "commercial",
        policy_count: 3,
        total_premium: 24000,
        next_expiry_date: "2026-12-15",
        days_to_renewal: 18,
      },
    ],
    personal: [
      {
        customer_code: "100001",
        client_name: "Alice Smith",
        segment: "personal",
        policy_count: 2,
        total_premium: 5400,
        next_expiry_date: "2027-01-10",
        days_to_renewal: 44,
      },
    ],
    commercial: [
      {
        customer_code: "200001",
        client_name: "Rideau Valley Mechanical",
        segment: "commercial",
        policy_count: 3,
        total_premium: 24000,
        next_expiry_date: "2026-12-15",
        days_to_renewal: 18,
      },
    ],
  },
  bundling_health: {
    total_personal_clients: 22,
    bundled_count: 14,
    auto_only_count: 5,
    home_only_count: 3,
    other_count: 0,
    bundled_pct: 63.6,
    policies_per_household: 1.55,
    mono_line_count: 8,
    est_cross_sell_premium: 18500,
  },
  renewal_wave: {
    months: [
      { month: "2026-11", label: "Nov 2026", count: 10, total_premium: 22000, at_risk_commission: 1900, is_peak: false },
      { month: "2026-12", label: "Dec 2026", count: 14, total_premium: 32000, at_risk_commission: 2800, is_peak: true },
      { month: "2027-01", label: "Jan 2027", count: 8, total_premium: 18000, at_risk_commission: 1500, is_peak: false },
      { month: "2027-02", label: "Feb 2027", count: 6, total_premium: 14000, at_risk_commission: 1200, is_peak: false },
    ],
    total_count: 38,
    total_premium: 86000,
    total_commission: 7400,
  },
  book_growth: {
    d30: {
      nbs_count: 5,
      nbs_premium: 12000,
      rwl_count: 10,
      rwl_premium: 22000,
      pch_count: 2,
      pch_premium: 800,
      xlc_count: 1,
      xlc_premium: -2100,
      net_policy_change: 4,
      net_premium_change: 10700,
    },
    d90: {
      nbs_count: 15,
      nbs_premium: 36000,
      rwl_count: 30,
      rwl_premium: 66000,
      pch_count: 6,
      pch_premium: 2400,
      xlc_count: 3,
      xlc_premium: -6000,
      net_policy_change: 12,
      net_premium_change: 32400,
    },
    ytd: {
      nbs_count: 40,
      nbs_premium: 98000,
      rwl_count: 90,
      rwl_premium: 205000,
      pch_count: 18,
      pch_premium: 5400,
      xlc_count: 8,
      xlc_premium: -16000,
      net_policy_change: 32,
      net_premium_change: 87400,
    },
  },
  prospect_pipeline: {
    total_active: 9,
    new_contacted_count: 5,
    new_contacted_premium: 11200,
    quoted_count: 4,
    quoted_premium: 14800,
    x_dates_45d_count: 2,
    x_dates_overdue_count: 1,
    upcoming_x_dates: [
      {
        quote_id: 88,
        customer_code: "300001",
        client_name: "Natalie Bouchard",
        line_of_business: "Personal Auto",
        insurance_company: "Aviva",
        premium: 2400,
        x_date: "2026-11-25",
        days_remaining: -2,
        overdue: true,
      },
    ],
  },
  book_hygiene: {
    categories_needing_review: 3,
    pending_financials_14d: 1,
    unreconciled_prior_count: 22,
    unreconciled_prior_commission: 6729,
    latest_payment_month: "2026-11",
    latest_payment_label: "Nov 2026",
    uncontacted_renewals_30d: 4,
    opening_premium_unrecorded: 0,
  },
};

describe("DashboardDeskView", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it("renders all 3 zones with separate Monthly & Yearly Earnings panels and merges today schedule", async () => {
    vi.spyOn(dashboardDeskApi, "getSummary").mockResolvedValue(sampleSummary);
    vi.spyOn(googleCalendarApi, "getStatus").mockResolvedValue({
      data: { data: { connected: true, email: "broker@example.com" } },
    });
    vi.spyOn(googleCalendarApi, "getEvents").mockResolvedValue({
      data: {
        data: [
          {
            id: "gcal-55",
            title: "Lunch with Aviva rep",
            start: `${localTodayIso()}T12:00:00`,
            end: `${localTodayIso()}T13:00:00`,
            allDay: false,
            color: "#16a34a",
            contrastColor: "#ffffff",
            extendedProps: {
              source: "google",
              gcal_id: "55",
              description: "",
              location: "Downtown",
              html_link: "",
            },
          },
        ],
      },
    });

    const wrapper = mount(DashboardDeskView, {
      global: {
        plugins: [PrimeVue, ToastService],
        directives: { tooltip: () => {} },
        stubs: {
          Dialog: {
            props: ["visible"],
            template: '<div v-if="visible"><slot /></div>',
          },
          RouterLink: {
            props: ["to"],
            template: '<a :href="typeof to === \'string\' ? to : \'#\'"><slot /></a>',
          },
          Select: {
            props: ["modelValue", "options", "disabled"],
            emits: ["change"],
            template:
              '<select :value="modelValue" :disabled="disabled"><option v-for="o in options" :key="o.value" :value="o.value">{{ o.label }}</option></select>',
          },
        },
      },
    });
    await flushPromises();

    // Zone 1 KPIs
    expect(wrapper.text()).toContain("Needs Attention");
    expect(wrapper.text()).toContain("Pending Financials");
    expect(wrapper.text()).toContain("42 active");

    // Zone 2 Left: Action Queue + Renewal Pulse (with retention & next month)
    expect(wrapper.text()).toContain("Alice Smith");
    expect(wrapper.text()).toContain("General task");
    expect(wrapper.text()).toContain("6 of 10 worked");
    expect(wrapper.text()).toContain("92.5% 90d retention");
    expect(wrapper.text()).toContain("Dec 2026");

    // Zone 2 Right: Today schedule + separate Monthly Earnings & Yearly Earnings panels
    expect(wrapper.text()).toContain("Lunch with Aviva rep");
    expect(wrapper.text()).toContain("Call underwriter");
    expect(wrapper.text()).toContain("Monthly Earnings");
    expect(wrapper.text()).toContain("Yearly Earnings");
    expect(wrapper.text()).toContain("+14% YoY");
    expect(wrapper.text()).toContain("22 unreconciled");
    expect(wrapper.find('[data-widget-id="monthly-earnings"]').exists()).toBe(true);
    expect(wrapper.find('[data-widget-id="yearly-earnings"]').exists()).toBe(true);

    // Zone 3 Bottom: All 4 operational review cards
    expect(wrapper.text()).toContain("Work in Progress");
    expect(wrapper.text()).toContain("Diana Prince");
    expect(wrapper.text()).toContain("Commission & Statement Watch");
    expect(wrapper.text()).toContain("12 of 34 checked off");
    expect(wrapper.text()).toContain("Recent Book Activity");
    expect(wrapper.text()).toContain("Evan Wright");
    expect(wrapper.text()).toContain("Personal Lines Cross-Sell Opportunities");
    expect(wrapper.text()).toContain("Fiona Brooks");
    expect(wrapper.text()).toContain("Pitch Home");

    // All 7 newly added shortlisted Desk cards render with live data
    expect(wrapper.text()).toContain("Book of Business");
    expect(wrapper.text()).toContain("Personal vs. Commercial Split");
    expect(wrapper.text()).toContain("4-Month Renewal Wave");
    expect(wrapper.text()).toContain("38 policies");
    expect(wrapper.text()).toContain("Book Hygiene & Servicing");
    expect(wrapper.text()).toContain("Pending financials > 14 days");
    expect(wrapper.text()).toContain("Book Growth & Policy Flow");
    expect(wrapper.text()).toContain("+$11K net");
    expect(wrapper.text()).toContain("Top Keystone Accounts");
    expect(wrapper.text()).toContain("Rideau Valley Mechanical");
    expect(wrapper.text()).toContain("Personal Bundling Health");
    expect(wrapper.text()).toContain("63.6% bundled");
    expect(wrapper.text()).toContain("Prospects & X-Date Pipeline");
    expect(wrapper.text()).toContain("Natalie Bouchard");

    // Standardized height tiers (2 fixed tiers: compact / standard, plus uniform grow cap)
    expect(wrapper.find('[data-widget-id="book-snapshot"]').attributes("data-card-size")).toBe(
      "compact",
    );
    expect(wrapper.find('[data-widget-id="renewal-pulse"]').attributes("data-card-size")).toBe(
      "compact",
    );
    expect(wrapper.find('[data-widget-id="bundling-health"]').attributes("data-card-size")).toBe(
      "compact",
    );
    expect(wrapper.find('[data-widget-id="monthly-earnings"]').attributes("data-card-size")).toBe(
      "compact",
    );
    expect(wrapper.find('[data-widget-id="yearly-earnings"]').attributes("data-card-size")).toBe(
      "standard",
    );
    expect(wrapper.find('[data-widget-id="book-growth"]').attributes("data-card-size")).toBe(
      "standard",
    );
    expect(wrapper.find('[data-widget-id="action-queue"]').attributes("data-card-size")).toBe(
      "grow",
    );
    expect(wrapper.find('[data-widget-id="top-accounts"]').attributes("data-card-size")).toBe(
      "grow",
    );

    // Customize mode enables drag handles, toggles Compact/Standard for non-scrollable cards, hides a card, persists layout, and resets to default
    const customizeBtn = wrapper.findAll("button").find((b) => b.text().includes("Customize"))!;
    await customizeBtn.trigger("click");
    await flushPromises();

    expect(wrapper.find('[data-testid="desk-customize-banner"]').exists()).toBe(true);

    // Every drag zone uses SortableJS pointer fallback so Windows Tauri WebView2
    // (whose OLE IDropTarget is hooked for Outlook/Explorer file drops) can reorder cards.
    const dragZones = wrapper.findAllComponents(VueDraggable);
    expect(dragZones).toHaveLength(4);
    for (const zone of dragZones) {
      const props = zone.props() as Record<string, unknown>;
      expect(props.forceFallback).toBe(true);
      expect(props.fallbackOnBody).toBe(true);
      expect(props.draggable).toBe(".desk-widget-item");
      expect(props.disabled).toBe(false);
    }

    // Non-scrollable cards offer Compact/Standard toggle; scrollable cards do not
    const monthlyStdBtn = wrapper.find('button[aria-label="Set Monthly Earnings to Standard"]');
    expect(monthlyStdBtn.exists()).toBe(true);
    expect(wrapper.find('button[aria-label="Set Action Queue to Compact"]').exists()).toBe(false);

    await monthlyStdBtn.trigger("click");
    await flushPromises();
    expect(wrapper.find('[data-widget-id="monthly-earnings"]').attributes("data-card-size")).toBe(
      "standard",
    );
    expect(wrapper.text()).toContain("Effective commission rate");

    const growthCompactBtn = wrapper.find(
      'button[aria-label="Set Book Growth & Policy Flow to Compact"]',
    );
    expect(growthCompactBtn.exists()).toBe(true);
    await growthCompactBtn.trigger("click");
    await flushPromises();
    expect(wrapper.find('[data-widget-id="book-growth"]').attributes("data-card-size")).toBe(
      "compact",
    );

    const hideYearlyBtn = wrapper.find('button[aria-label="Hide Yearly Earnings"]');
    expect(hideYearlyBtn.exists()).toBe(true);
    await hideYearlyBtn.trigger("click");
    await flushPromises();

    expect(wrapper.find('[data-widget-id="yearly-earnings"]').exists()).toBe(false);
    const saved = JSON.parse(localStorage.getItem("dashboardDeskLayout") || "{}") as {
      rail?: string[];
      sizes?: Record<string, string>;
    };
    expect(saved.rail).not.toContain("yearly-earnings");
    expect(saved.sizes?.["monthly-earnings"]).toBe("standard");
    expect(saved.sizes?.["book-growth"]).toBe("compact");

    const resetBtn = wrapper.findAll("button").find((b) => b.text().includes("Reset Default"))!;
    await resetBtn.trigger("click");
    await flushPromises();
    expect(wrapper.find('[data-widget-id="yearly-earnings"]').exists()).toBe(true);
    expect(wrapper.find('[data-widget-id="monthly-earnings"]').attributes("data-card-size")).toBe(
      "compact",
    );
    expect(wrapper.find('[data-widget-id="book-growth"]').attributes("data-card-size")).toBe(
      "standard",
    );
  });
});
