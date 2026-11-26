import { afterEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import ToastService from "primevue/toastservice";
import RewriteBookOfBusinessPage from "./RewriteBookOfBusinessPage.vue";
import type { RewriteBookOfBusinessResponse } from "@/services/policyRewriteAnalyticsApi";

const mocks = vi.hoisted(() => ({
  getBookOfBusiness: vi.fn(),
  downloadBookOfBusinessPdf: vi.fn(),
  downloadNative: vi.fn(),
  push: vi.fn(),
}));

vi.mock("@/services/policyRewriteAnalyticsApi", () => ({
  policyRewriteAnalyticsApi: {
    getBookOfBusiness: mocks.getBookOfBusiness,
    downloadBookOfBusinessPdf: mocks.downloadBookOfBusinessPdf,
  },
}));

vi.mock("@/utils/native", () => ({
  downloadNative: mocks.downloadNative,
}));

vi.mock("vue-router", () => ({
  useRouter: () => ({ push: mocks.push }),
}));

let wrapper: VueWrapper | undefined;

afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
  vi.unstubAllGlobals();
});

function makeBookResponse(): RewriteBookOfBusinessResponse {
  const extraCompanies = Array.from({ length: 8 }, (_, idx) => ({
    id: idx + 10,
    name: `Carrier ${idx + 4}`,
    policy_count: 2,
    total_premium: 5000,
    total_commission: 400,
    lines_of_business: [
      {
        name: "Personal Auto",
        business_segment: "personal",
        policy_count: 2,
        total_premium: 5000,
        total_commission: 400,
      },
    ],
  }));

  return {
    date_range: { from: "2025-11-26", to: "2026-11-26" },
    agent: { id: 1, name: "Kevin Martel" },
    summary: {
      total_policies: 66,
      total_premium: 190000,
      total_commission: 16200,
      company_count: 11,
      unique_accounts: 38,
      personal: { count: 46, premium: 120000, commission: 10200, unique_accounts: 26 },
      commercial: { count: 20, premium: 70000, commission: 6000, unique_accounts: 14 },
    },
    renewal_exposure: {
      days_0_30: { policy_count: 6, premium: 18500 },
      days_31_60: { policy_count: 8, premium: 24000 },
      days_61_90: { policy_count: 5, premium: 14200 },
    },
    companies: [
      {
        id: 1,
        name: "Intact Insurance",
        policy_count: 25,
        total_premium: 75000,
        total_commission: 6500,
        lines_of_business: [
          {
            name: "Personal Auto",
            business_segment: "personal",
            policy_count: 15,
            total_premium: 40000,
            total_commission: 3300,
          },
          {
            name: "Commercial General Liability",
            business_segment: "commercial",
            policy_count: 10,
            total_premium: 35000,
            total_commission: 3200,
          },
        ],
      },
      {
        id: 2,
        name: "Economical Insurance",
        policy_count: 15,
        total_premium: 45000,
        total_commission: 3900,
        lines_of_business: [
          {
            name: "Homeowners",
            business_segment: "personal",
            policy_count: 15,
            total_premium: 45000,
            total_commission: 3900,
          },
        ],
      },
      {
        id: 3,
        name: "Travelers Canada",
        policy_count: 10,
        total_premium: 30000,
        total_commission: 2600,
        lines_of_business: [
          {
            name: "Commercial Property",
            business_segment: "commercial",
            policy_count: 10,
            total_premium: 30000,
            total_commission: 2600,
          },
        ],
      },
      ...extraCompanies,
    ],
  };
}

function mountPage() {
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    addListener: vi.fn(),
    removeListener: vi.fn(),
  }));
  wrapper = mount(RewriteBookOfBusinessPage, {
    global: {
      plugins: [PrimeVue, ToastService],
    },
  });
  return wrapper;
}

it("renders the 5-card KPI strip, Top-8 + Other carrier rollup, renewal exposure, and omits CSV export", async () => {
  mocks.getBookOfBusiness.mockResolvedValue(makeBookResponse());
  const view = mountPage();
  await flushPromises();

  expect(mocks.getBookOfBusiness).toHaveBeenCalledWith({ active_only: true });
  const text = view.text();
  expect(text).toContain("For Kevin Martel");
  expect(text).toContain("$190,000");
  expect(text).toContain("38");
  expect(text).toContain("1.74 policies / account");
  expect(text).toContain("$16,200");
  expect(text).toContain("8.5% effective net rate");
  expect(text).toContain("Other (3 insurers)");
  expect(text).toContain("Next 30d");
  expect(text).toContain("$18,500");
  expect(text).not.toContain("Export CSV");
});

it("filters by business segment, toggles By Line of Business, and expands carrier breakdown", async () => {
  mocks.getBookOfBusiness.mockResolvedValue(makeBookResponse());
  const view = mountPage();
  await flushPromises();

  // Filter to Commercial
  const commercialBtn = view
    .findAll("button")
    .find((b) => b.text().trim() === "Commercial")!;
  await commercialBtn.trigger("click");
  await flushPromises();

  expect(view.text()).toContain("Commercial lines only");
  expect(view.text()).toContain("By Insurer (2)");
  expect(view.text()).toContain("By Line of Business (2)");

  // Switch to By Line of Business and expand Commercial General Liability
  const lobTabBtn = view
    .findAll("button")
    .find((b) => b.text().includes("By Line of Business"))!;
  await lobTabBtn.trigger("click");
  await flushPromises();

  const cglRow = view.findAll("tbody tr").find((tr) => tr.text().includes("Commercial General Liability"))!;
  await cglRow.trigger("click");
  await flushPromises();

  expect(view.text()).toContain("Intact Insurance");
  expect(view.text()).toContain("100.0%");
});

it("reloads with active_only=false when switching to Trailing 12 Months and opens Renewals Pipeline", async () => {
  mocks.getBookOfBusiness.mockResolvedValue(makeBookResponse());
  const view = mountPage();
  await flushPromises();

  const renewalsBtn = view
    .findAll("button")
    .find((b) => b.text().includes("Open Renewals Pipeline"))!;
  await renewalsBtn.trigger("click");
  expect(mocks.push).toHaveBeenCalledWith("/rewrite-renewals");

  const trailingBtn = view
    .findAll("button")
    .find((b) => b.text().trim() === "Trailing 12 Months")!;
  await trailingBtn.trigger("click");
  await flushPromises();

  expect(mocks.getBookOfBusiness).toHaveBeenLastCalledWith({ active_only: false });
});

it("downloads the Book of Business PDF report using the active scope and segment filter", async () => {
  mocks.getBookOfBusiness.mockResolvedValue(makeBookResponse());
  const pdfBlob = new Blob(["%PDF-1.4"], { type: "application/pdf" });
  mocks.downloadBookOfBusinessPdf.mockResolvedValue({
    blob: pdfBlob,
    filename: "Book_of_Business_Kevin_Martel_InForce_Commercial_2026-11-26.pdf",
  });
  mocks.downloadNative.mockResolvedValue(null);

  const view = mountPage();
  await flushPromises();

  const commercialBtn = view.findAll("button").find((b) => b.text().trim() === "Commercial")!;
  await commercialBtn.trigger("click");
  await flushPromises();

  const pdfBtn = view.findAll("button").find((b) => b.text().includes("PDF Report"))!;
  await pdfBtn.trigger("click");
  await flushPromises();

  expect(mocks.downloadBookOfBusinessPdf).toHaveBeenCalledWith({
    active_only: true,
    segment: "commercial",
  });
  expect(mocks.downloadNative).toHaveBeenCalledWith(
    "Book_of_Business_Kevin_Martel_InForce_Commercial_2026-11-26.pdf",
    pdfBlob,
  );
});
