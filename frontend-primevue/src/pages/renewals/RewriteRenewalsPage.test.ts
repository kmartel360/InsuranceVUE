import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import ToastService from "primevue/toastservice";
import RewriteRenewalsPage from "./RewriteRenewalsPage.vue";
import {
  policyRewriteRenewalsApi,
  type RewriteRenewalTerm,
  type RewriteRenewalsResponse,
} from "@/services/policyRewriteRenewalsApi";
import { policyRewriteApi } from "@/services/policyRewriteApi";

const routerMocks = vi.hoisted(() => ({
  push: vi.fn(),
  replace: vi.fn(),
  query: {} as Record<string, string>,
}));

vi.mock("vue-router", () => ({
  useRoute: () => ({ query: routerMocks.query }),
  useRouter: () => ({ push: routerMocks.push, replace: routerMocks.replace }),
  RouterLink: {
    props: ["to"],
    template: '<a :data-to="JSON.stringify(to)"><slot /></a>',
  },
}));

vi.mock("@/stores/auth", () => ({
  useAuthStore: () => ({
    user: { id: 1 },
    canManageOwned: () => true,
    hasPermission: () => true,
  }),
}));

vi.mock("@/modules/policy-rewrite/components/RewritePolicyActionDialog.vue", () => ({
  default: {
    name: "RewritePolicyActionDialog",
    props: ["policy", "customerCode", "action"],
    emits: ["close", "saved", "renewed"],
    template:
      '<div data-testid="renewals-action-dialog" :data-policy-id="policy.id">' +
      '<button type="button" data-testid="finish-renewal" @click="$emit(\'renewed\', { ...policy, id: 88 }); $emit(\'saved\'); $emit(\'close\')">Finish</button>' +
      "</div>",
  },
}));

function isoOffset(days: number): string {
  const d = new Date();
  d.setDate(d.getDate() + days);
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

const sampleTerms: RewriteRenewalTerm[] = [
  {
    id: 10,
    version: 2,
    policy_number: "AUTO-100",
    customer_code: "100001",
    client_name: "Alice Martin",
    start_date: "2025-12-01",
    expiry_date: isoOffset(5),
    line_of_business: "Personal Auto",
    coverage_type: "auto",
    contract_type: "auto",
    insurance_company: "Intact",
    premium: 2400,
    commission_rate: 0.125,
    at_risk_commission: 300,
    renewal_status: "pending",
  },
  {
    id: 11,
    version: 3,
    policy_number: "HOME-200",
    customer_code: "100002",
    client_name: "Bob Singh",
    start_date: "2025-12-15",
    expiry_date: isoOffset(22),
    line_of_business: "Homeowners",
    coverage_type: "home",
    contract_type: "home",
    insurance_company: "Aviva",
    premium: 1800,
    commission_rate: 0.15,
    at_risk_commission: 270,
    renewal_status: "contacted",
  },
  {
    id: 12,
    version: 1,
    policy_number: "COMM-300",
    customer_code: "100003",
    client_name: "Cedar Contracting",
    start_date: "2025-12-20",
    expiry_date: isoOffset(25),
    line_of_business: "Commercial General Liability",
    coverage_type: "commercial",
    contract_type: "commercial",
    insurance_company: "Economical",
    premium: 5000,
    commission_rate: 0.15,
    at_risk_commission: 750,
    renewal_status: "quoted",
  },
];

const sampleResponse: RewriteRenewalsResponse = {
  terms: sampleTerms,
  label: "2026-12",
  count: sampleTerms.length,
  total: sampleTerms.length,
  range_start: "2026-12-01",
  range_end: "2027-01-01",
};

let wrapper: VueWrapper | null = null;

function mountPage() {
  wrapper = mount(RewriteRenewalsPage, {
    global: {
      plugins: [PrimeVue, ToastService],
      directives: { tooltip: () => {} },
      stubs: {
        RouterLink: {
          props: ["to"],
          template: '<a :data-to="JSON.stringify(to)"><slot /></a>',
        },
        Select: {
          props: ["modelValue", "options", "disabled"],
          emits: ["change", "update:modelValue"],
          template:
            '<select :value="modelValue" :disabled="disabled" @change="$emit(\'change\', { value: $event.target.value }); $emit(\'update:modelValue\', $event.target.value)"><option v-for="o in options" :key="typeof o === \'string\' ? o : o.value" :value="typeof o === \'string\' ? o : o.value">{{ typeof o === "string" ? o : o.label }}</option></select>',
        },
      },
    },
  });
  return wrapper;
}

describe("RewriteRenewalsPage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    routerMocks.push.mockReset();
    routerMocks.replace.mockReset();
    routerMocks.query = {};
  });

  afterEach(() => {
    wrapper?.unmount();
    wrapper = null;
  });

  it("renders KPIs, links all lines (Auto, Home, Commercial) to their detail routes, and filters by status", async () => {
    vi.spyOn(policyRewriteRenewalsApi, "list").mockResolvedValue(sampleResponse);

    mountPage();
    await flushPromises();

    const text = wrapper!.text();
    expect(text).toContain("Alice Martin");
    expect(text).toContain("Bob Singh");
    expect(text).toContain("Cedar Contracting");
    expect(text).toContain("1 due ≤ 14d");

    const links = wrapper!.findAll("a").map((a) => a.attributes("data-to") ?? "");
    expect(links.some((to) => to.includes("policy-rewrite-auto-detail"))).toBe(true);
    expect(links.some((to) => to.includes("policy-rewrite-home-detail"))).toBe(true);
    expect(links.some((to) => to.includes("policy-rewrite-commercial-detail"))).toBe(true);

    // Filter to Due <= 14d
    const urgentPill = wrapper!
      .findAll("button")
      .find((b) => b.text().includes("Due ≤ 14d"));
    expect(urgentPill).toBeDefined();
    await urgentPill!.trigger("click");

    expect(wrapper!.text()).toContain("Alice Martin");
    expect(wrapper!.text()).not.toContain("Bob Singh");
    expect(wrapper!.text()).not.toContain("Cedar Contracting");
  });

  it("switches renewal windows and reloads with query sync", async () => {
    const listSpy = vi.spyOn(policyRewriteRenewalsApi, "list").mockResolvedValue(sampleResponse);

    mountPage();
    await flushPromises();
    expect(listSpy).toHaveBeenCalledTimes(1);

    const thirtyBtn = wrapper!
      .findAll("button")
      .find((b) => b.text().trim() === "30 Days");
    expect(thirtyBtn).toBeDefined();
    await thirtyBtn!.trigger("click");
    await flushPromises();

    expect(listSpy).toHaveBeenLastCalledWith({ window: "30" });
    expect(routerMocks.replace).toHaveBeenCalledWith({ query: { window: "30" } });
  });

  it("allows renewing Home and Commercial policies directly from the table and refreshes", async () => {
    const listSpy = vi.spyOn(policyRewriteRenewalsApi, "list").mockResolvedValue(sampleResponse);
    const quoteSpy = vi.spyOn(policyRewriteApi, "getQuote").mockResolvedValue({
      id: 11,
      version: 3,
      client_customer_code: "100002",
      status: "issued",
      recorded_status: "issued",
      policy_number: "HOME-200",
      coverage_type: "home",
      contract_type: "home",
      start_date: "2025-12-15",
      expiry_date: "2026-12-15",
      premium: 1800,
    } as never);

    mountPage();
    await flushPromises();

    // Click the second Renew button (Home policy row, sorted by expiry_date asc)
    const renewButtons = wrapper!
      .findAll("button")
      .filter((b) => b.text().trim() === "Renew");
    expect(renewButtons).toHaveLength(3);
    await renewButtons[1]!.trigger("click");
    await flushPromises();

    expect(quoteSpy).toHaveBeenCalledWith("100002", 11);
    expect(wrapper!.find('[data-testid="renewals-action-dialog"]').exists()).toBe(true);

    await wrapper!.find('[data-testid="finish-renewal"]').trigger("click");
    await flushPromises();

    expect(listSpy).toHaveBeenCalledTimes(2);
    expect(wrapper!.find('[data-testid="renewals-action-dialog"]').exists()).toBe(false);
  });
});
