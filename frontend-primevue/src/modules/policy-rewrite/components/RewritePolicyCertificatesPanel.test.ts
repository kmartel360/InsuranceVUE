import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import RewritePolicyCertificatesPanel from "./RewritePolicyCertificatesPanel.vue";
import {
  policyRewriteDocumentsApi,
  type RewriteCertificate,
} from "@/services/policyRewriteDocumentsApi";

vi.mock("@/services/policyRewriteDocumentsApi", async (importOriginal) => {
  const actual =
    await importOriginal<typeof import("@/services/policyRewriteDocumentsApi")>();
  return {
    ...actual,
    policyRewriteDocumentsApi: {
      ...actual.policyRewriteDocumentsApi,
      listQuoteCertificates: vi.fn(),
      batchReissueCertificates: vi.fn(),
      updateCertificate: vi.fn(),
      deliverCertificate: vi.fn(),
      exportCertificateEml: vi.fn(),
      viewDocument: vi.fn(),
    },
  };
});

vi.mock("@/utils/native", () => ({
  viewNative: vi.fn(),
  downloadNative: vi.fn(),
}));

const sampleCert = (overrides: Partial<RewriteCertificate> = {}): RewriteCertificate => ({
  id: 101,
  client_customer_code: "894487",
  quote_id: 42,
  document_id: 501,
  document_filename: "Certificate_of_Liability_Insurance.pdf",
  download_url: "/api/documents/501/download",
  certificate_kind: "commercial_liability",
  status: "active",
  certificate_holder_id: 7,
  certificate_holder: {
    name: "Town of Milton",
    address1: "150 Mary Street",
    city: "Milton",
    province: "ON",
    postal_code: "L9T 6Z5",
  },
  additional_insured_id: 7,
  additional_insured_same_as_holder: true,
  additional_insured: { name: "Town of Milton" },
  description_line1: "Municipal Streetlight Contract",
  description_line2: null,
  cancellation_notice_days: "30",
  custom_coverages: [],
  broker_fax: null,
  reissued_from_id: null,
  superseded_by_id: null,
  delivery_email: "risk@milton.ca",
  delivery_method: "smtp",
  sent_at: "2026-11-28T14:00:00",
  sent_by_email: "broker@example.com",
  issued_at: "2026-11-28T13:55:00",
  issued_by_email: "broker@example.com",
  notes: null,
  policy_number: "CGL-2026-001",
  policy_start_date: "2026-01-01",
  policy_expiry_date: "2027-01-01",
  insurer_name: "Aviva",
  ...overrides,
});

let wrapper: VueWrapper | undefined;

beforeEach(() => {
  vi.clearAllMocks();
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    value: vi.fn().mockImplementation((query: string) => ({
      matches: false,
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  });
});

afterEach(() => {
  wrapper?.unmount();
  wrapper = undefined;
});

function mountPanel() {
  return mount(RewritePolicyCertificatesPanel, {
    props: {
      customerCode: "894487",
      quoteId: 42,
      quoteVersion: 3,
      policyNumber: "CGL-2026-001",
      policyStartDate: "2026-01-01",
      policyExpiryDate: "2027-01-01",
    },
    global: {
      plugins: [PrimeVue],
      stubs: {
        Dialog: {
          props: ["visible", "header"],
          template:
            '<div v-if="visible" class="stub-dialog"><slot /><slot name="footer" /></div>',
        },
        RewriteCommercialLiabilityCertDialog: true,
      },
    },
  });
}

describe("RewritePolicyCertificatesPanel", () => {
  it("renders tracked COIs, renewal carryover banner, and submits batch reissue", async () => {
    const priorCert = sampleCert({
      id: 88,
      quote_id: 30,
      certificate_holder: { name: "Oakville Mall LP", city: "Oakville", province: "ON" },
      delivery_email: "coi@oakvillemall.ca",
      sent_at: null,
    });
    vi.mocked(policyRewriteDocumentsApi.listQuoteCertificates).mockResolvedValue({
      quote_id: 42,
      renewal_of_id: 30,
      smtp_configured: true,
      certificates: [sampleCert()],
      prior_term_certificates: [priorCert],
    });
    vi.mocked(policyRewriteDocumentsApi.batchReissueCertificates).mockResolvedValue({
      count: 1,
      created: [
        {
          certificate: sampleCert({ id: 102, reissued_from_id: 88 }),
          document: {
            id: 502,
            filename: "COI.pdf",
            mime_type: "application/pdf",
            file_size: 1000,
            uploaded_by: "broker@example.com",
            uploaded_at: "2026-11-29",
            notes: null,
            policy_number: "CGL-2026-001",
            policy_rewrite_quote_id: 42,
            policy_rewrite_revision_id: null,
            policy_rewrite_cancellation_id: null,
            policy_rewrite_document_template_id: null,
            document_category_id: 1,
            category_name: "CERTIFICATE",
          },
          download_url: "/api/documents/502/download",
        },
      ],
    });

    wrapper = mountPanel();
    await flushPromises();

    expect(wrapper.text()).toContain("Town of Milton");
    expect(wrapper.text()).toContain("30-day cancel notice");
    expect(wrapper.text()).toContain("risk@milton.ca");
    expect(wrapper.find('[data-testid="coi-renewal-banner"]').exists()).toBe(true);

    // Open Renewal Batch Reissue checklist and submit
    await wrapper.get('[data-testid="coi-carryover-btn"]').trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("Oakville Mall LP");

    await wrapper.get('[data-testid="coi-batch-submit-btn"]').trigger("click");
    await flushPromises();

    expect(policyRewriteDocumentsApi.batchReissueCertificates).toHaveBeenCalledWith(
      "894487",
      42,
      expect.objectContaining({
        saved_quote: true,
        version: 3,
        items: [
          expect.objectContaining({
            source_certificate_id: 88,
            delivery_email: "coi@oakvillemall.ca",
            supersede_previous: true,
          }),
        ],
      }),
    );
  });

  it("supports marking an active COI inactive and logging delivery", async () => {
    vi.mocked(policyRewriteDocumentsApi.listQuoteCertificates).mockResolvedValue({
      quote_id: 42,
      renewal_of_id: null,
      smtp_configured: false,
      certificates: [sampleCert({ sent_at: null })],
      prior_term_certificates: [],
    });
    vi.mocked(policyRewriteDocumentsApi.updateCertificate).mockResolvedValue(
      sampleCert({ status: "inactive" }),
    );
    vi.mocked(policyRewriteDocumentsApi.deliverCertificate).mockResolvedValue({
      certificate: sampleCert({ delivery_method: "external", sent_at: "2026-11-29T10:00:00" }),
      email_log_id: 9,
      activity_id: 12,
    });

    wrapper = mountPanel();
    await flushPromises();

    await wrapper.get('[data-testid="coi-toggle-status-btn"]').trigger("click");
    await flushPromises();
    expect(policyRewriteDocumentsApi.updateCertificate).toHaveBeenCalledWith("894487", 42, 101, {
      status: "inactive",
    });

    await wrapper.get('[data-testid="coi-deliver-btn"]').trigger("click");
    await flushPromises();
    await wrapper.get('[data-testid="coi-deliver-external-btn"]').trigger("click");
    await flushPromises();

    expect(policyRewriteDocumentsApi.deliverCertificate).toHaveBeenCalledWith(
      "894487",
      42,
      101,
      expect.objectContaining({
        method: "external",
        to_email: "risk@milton.ca",
      }),
    );
  });
});
