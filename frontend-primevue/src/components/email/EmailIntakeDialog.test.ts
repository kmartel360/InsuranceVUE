import { afterEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, shallowMount, type VueWrapper } from "@vue/test-utils";
import EmailIntakeDialog from "./EmailIntakeDialog.vue";

const mocks = vi.hoisted(() => ({
  parseFile: vi.fn(),
  getAccountEnrichment: vi.fn(),
  ingest: vi.fn(),
  categories: vi.fn(),
  toastAdd: vi.fn(),
}));

vi.mock("@/services/emailIntakeApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/services/emailIntakeApi")>()),
  emailIntakeApi: {
    parseFile: mocks.parseFile,
    getAccountEnrichment: mocks.getAccountEnrichment,
    ingest: mocks.ingest,
  },
}));
vi.mock("@/services/documentCategoriesApi", () => ({
  getClientDocumentCategories: mocks.categories,
}));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toastAdd }) }));

let wrapper: VueWrapper | undefined;

afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
});

describe("EmailIntakeDialog", () => {
  it("parses dropped email, selects matched account, enables missing-email enrichment, and logs closed activity", async () => {
    mocks.categories.mockResolvedValue([
      { id: 7, name: "General Documents", is_active: true },
    ]);
    mocks.parseFile.mockResolvedValue({
      success: true,
      parsed: {
        from_name: "Sarah Jenkins",
        from_email: "sarah.new@gmail.com",
        to_emails: ["broker@brokerage.ca"],
        cc_emails: [],
        subject: "RE: Remove collision",
        sent_at: "2026-11-18T19:30:00",
        body_text: "Please remove collision on the Civic.",
        message_id: "<m1@gmail.com>",
        content_hash: "abc123",
        signature_phones: ["(416) 555-0199"],
        attachments: [
          {
            index: 0,
            filename: "signed_form.pdf",
            content_type: "application/pdf",
            size: 4096,
            is_inline_signature_image: false,
            allowed_for_documents: true,
          },
        ],
      },
      matches: [
        {
          customer_code: "880002",
          account_name: "Sarah Jenkins",
          existing_emails: [],
          policies: [{ id: 12, policy_number: "AUTO-5544", status: "issued", label: "AUTO-5544" }],
          members: [
            {
              id: 5,
              name: "Sarah Jenkins",
              member_type: "insured",
              is_primary: true,
              emails: [],
            },
          ],
          missing_emails: ["sarah.new@gmail.com"],
          missing_phones: ["(416) 555-0199"],
          duplicate_log_id: null,
          duplicate_logged_at: null,
          confidence: "medium",
          score: 75,
          match_reasons: ["Sender name matches Sarah Jenkins"],
          matched_policy_id: 12,
          matched_policy_number: "AUTO-5544",
        },
      ],
    });
    mocks.ingest.mockResolvedValue({
      success: true,
      email_log: { id: 99 },
      activity_id: 44,
      saved_documents: [{ id: 88, filename: "signed_form.pdf" }],
      contact_enrichment: {
        updated: true,
        target: "Sarah Jenkins",
        added_email: "sarah.new@gmail.com",
        added_phone: null,
      },
    });

    const emlFile = new File(["From: Sarah <sarah.new@gmail.com>"], "sarah.eml", {
      type: "message/rfc822",
    });

    wrapper = shallowMount(EmailIntakeDialog, {
      props: {
        modelValue: false,
        initialFile: emlFile,
      },
      global: {
        stubs: {
          Dialog: { template: "<div><slot /><slot name='footer' /></div>" },
        },
      },
    });

    await wrapper.setProps({ modelValue: true });
    await flushPromises();

    expect(mocks.parseFile).toHaveBeenCalledOnce();
    expect(wrapper.find('[data-testid="email-intake-contact-enrichment"]').exists()).toBe(true);

    const submitBtn = wrapper.find('[data-testid="email-intake-submit"]');
    await submitBtn.trigger("click");
    await flushPromises();

    expect(mocks.ingest).toHaveBeenCalledOnce();
    const [metaArg, fileArg] = mocks.ingest.mock.calls[0]!;
    expect(fileArg).toBe(emlFile);
    expect(metaArg).toMatchObject({
      customer_code: "880002",
      policy_id: 12,
      activity_status: "closed",
      selected_attachments: [{ index: 0, document_category_id: 7 }],
      contact_update: {
        member_id: 5,
        add_email: "sarah.new@gmail.com",
        email_type: "personal",
        add_phone: null,
      },
    });
  });
});
