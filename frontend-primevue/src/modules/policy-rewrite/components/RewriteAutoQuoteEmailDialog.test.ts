import { afterEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import { policyRewriteApi } from "@/services/policyRewriteApi";
import RewriteAutoQuoteEmailDialog from "./RewriteAutoQuoteEmailDialog.vue";

if (typeof globalThis.ResizeObserver === "undefined") {
  class ResizeObserverMock {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
  globalThis.ResizeObserver = ResizeObserverMock as unknown as typeof ResizeObserver;
}

const mocks = vi.hoisted(() => ({
  downloadNative: vi.fn(),
  canOpenOutlookClassic: vi.fn(() => false),
  openOutlookCompose: vi.fn(),
  blobToBase64: vi.fn(),
  toastAdd: vi.fn(),
}));

vi.mock("@/utils/native", () => ({ downloadNative: mocks.downloadNative }));
vi.mock("@/utils/platform", () => ({
  canOpenOutlookClassic: mocks.canOpenOutlookClassic,
  openOutlookCompose: mocks.openOutlookCompose,
  blobToBase64: mocks.blobToBase64,
}));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toastAdd }) }));

let wrapper: VueWrapper | null = null;

afterEach(() => {
  wrapper?.unmount();
  wrapper = null;
  vi.restoreAllMocks();
  mocks.downloadNative.mockReset();
  mocks.canOpenOutlookClassic.mockReset().mockReturnValue(false);
  mocks.openOutlookCompose.mockReset();
  mocks.blobToBase64.mockReset();
  mocks.toastAdd.mockReset();
});

const SAMPLE_DRAFT = {
  to: "deborah@example.com",
  subject: "Your Personal Auto Insurance Quote — Pembridge (Effective Nov 19, 2026)",
  body: "Hi Deborah,\n\nAttached is your quote.",
  filename: "Auto Quote Proposal - ARIB608821PA.pdf",
  insured_name: "Deborah Parsons",
  quote_ref: "ARIB608821PA",
};

function openDialog(initialSourceKey = "quote", contractType: "auto" | "home" = "auto") {
  wrapper = mount(RewriteAutoQuoteEmailDialog, {
    props: {
      modelValue: true,
      customerCode: "608821",
      quoteId: 1930,
      contractType,
      initialSourceKey,
    },
    global: {
      plugins: [PrimeVue],
      stubs: {
        Dialog: {
          template: "<div><slot /><slot name='footer' /></div>",
        },
      },
    },
  });
}

describe("RewriteAutoQuoteEmailDialog", () => {
  it("loads the quote email draft and supports copying and downloading the PDF", async () => {
    const draftSpy = vi
      .spyOn(policyRewriteApi, "getAutoQuoteProposalEmailDraft")
      .mockResolvedValue(SAMPLE_DRAFT);
    const blob = new Blob(["%PDF-1.4"], { type: "application/pdf" });
    const pdfSpy = vi
      .spyOn(policyRewriteApi, "downloadAutoQuoteProposal")
      .mockResolvedValue({ blob, filename: SAMPLE_DRAFT.filename });
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.assign(navigator, { clipboard: { writeText } });

    openDialog("quote");
    await flushPromises();

    expect(draftSpy).toHaveBeenCalledWith("608821", 1930, { saved_quote: true });
    expect((wrapper!.get("#quote-email-to").element as HTMLInputElement).value).toBe(
      "deborah@example.com",
    );
    expect((wrapper!.get("#quote-email-subject").element as HTMLInputElement).value).toBe(
      SAMPLE_DRAFT.subject,
    );

    const buttons = wrapper!.findAll("button");
    const copyBtn = buttons.find((b) => b.text().includes("Copy email"))!;
    await copyBtn.trigger("click");
    await flushPromises();
    expect(writeText).toHaveBeenCalledWith(SAMPLE_DRAFT.body);

    const downloadBtn = buttons.find((b) => b.text().includes("Download PDF"))!;
    await downloadBtn.trigger("click");
    await flushPromises();
    expect(pdfSpy).toHaveBeenCalledWith("608821", 1930, { saved_quote: true });
    expect(mocks.downloadNative).toHaveBeenCalledWith(SAMPLE_DRAFT.filename, blob);
  });

  it("opens Outlook Classic with the generated PDF attached in the desktop app", async () => {
    mocks.canOpenOutlookClassic.mockReturnValue(true);
    vi.spyOn(policyRewriteApi, "getAutoQuoteProposalEmailDraft").mockResolvedValue(SAMPLE_DRAFT);
    const blob = new Blob(["%PDF-1.4"], { type: "application/pdf" });
    vi.spyOn(policyRewriteApi, "downloadAutoQuoteProposal").mockResolvedValue({
      blob,
      filename: SAMPLE_DRAFT.filename,
    });
    mocks.blobToBase64.mockResolvedValue("JVBERi0xLjQ=");
    mocks.openOutlookCompose.mockResolvedValue("C:\\Temp\\quote.pdf");

    openDialog("revision:42");
    await flushPromises();

    const outlookBtn = wrapper!.findAll("button").find((b) => b.text().includes("Open in Outlook"))!;
    await outlookBtn.trigger("click");
    await flushPromises();

    expect(mocks.openOutlookCompose).toHaveBeenCalledWith({
      to: SAMPLE_DRAFT.to,
      subject: SAMPLE_DRAFT.subject,
      body: SAMPLE_DRAFT.body,
      fileName: SAMPLE_DRAFT.filename,
      fileData: "JVBERi0xLjQ=",
    });
    expect(wrapper!.emitted("update:modelValue")).toEqual([[false]]);
  });

  it("loads and downloads Home quote proposals when contractType is home", async () => {
    const homeDraft = {
      ...SAMPLE_DRAFT,
      subject: "Your Homeowner Insurance Quote — Aviva (Effective Oct 24, 2026)",
      filename: "Home Quote Proposal - ARIB014247HO.pdf",
    };
    const draftSpy = vi
      .spyOn(policyRewriteApi, "getHomeQuoteProposalEmailDraft")
      .mockResolvedValue(homeDraft);
    const blob = new Blob(["%PDF-1.4"], { type: "application/pdf" });
    const pdfSpy = vi
      .spyOn(policyRewriteApi, "downloadHomeQuoteProposal")
      .mockResolvedValue({ blob, filename: homeDraft.filename });

    openDialog("quote", "home");
    await flushPromises();

    expect(draftSpy).toHaveBeenCalledWith("608821", 1930, { saved_quote: true });
    expect((wrapper!.get("#quote-email-subject").element as HTMLInputElement).value).toBe(
      homeDraft.subject,
    );

    const downloadBtn = wrapper!.findAll("button").find((b) => b.text().includes("Download PDF"))!;
    await downloadBtn.trigger("click");
    await flushPromises();
    expect(pdfSpy).toHaveBeenCalledWith("608821", 1930, { saved_quote: true });
    expect(mocks.downloadNative).toHaveBeenCalledWith(homeDraft.filename, blob);
  });
});
