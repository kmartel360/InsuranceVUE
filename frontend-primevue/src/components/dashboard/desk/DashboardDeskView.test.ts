import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";
import PrimeVue from "primevue/config";
import ToastService from "primevue/toastservice";
import DashboardDeskView from "@/components/dashboard/desk/DashboardDeskView.vue";
import { dashboardDeskApi, type DeskDashboardSummary } from "@/services/dashboardDeskApi";
import { googleCalendarApi } from "@/services/googleCalendarApi";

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
  },
  book_breakdown: {
    by_lob: [{ name: "Personal Auto", policy_count: 25, total_premium: 75000 }],
    by_insurer: [{ name: "Aviva", policy_count: 20, total_premium: 62000 }],
  },
};

describe("DashboardDeskView", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders all 3 zones, merges today schedule with Google events, and emits switch-classic", async () => {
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
        stubs: {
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

    // Zone 2 Left: Action Queue + Renewal Pulse
    expect(wrapper.text()).toContain("Alice Smith");
    expect(wrapper.text()).toContain("General task");
    expect(wrapper.text()).toContain("6 of 10 worked");

    // Zone 2 Right: Today schedule + Earnings
    expect(wrapper.text()).toContain("Lunch with Aviva rep");
    expect(wrapper.text()).toContain("Call underwriter");
    expect(wrapper.text()).toContain("+14% YoY");

    // Zone 3 Bottom: Book Breakdown
    expect(wrapper.text()).toContain("Personal Auto");
    expect(wrapper.text()).toContain("Aviva");

    // A/B toggle emits switch-classic
    const classicBtn = wrapper.findAll("button").find((b) => b.text().trim() === "Classic");
    expect(classicBtn).toBeDefined();
    await classicBtn!.trigger("click");
    expect(wrapper.emitted("switch-classic")).toBeTruthy();
  });
});
