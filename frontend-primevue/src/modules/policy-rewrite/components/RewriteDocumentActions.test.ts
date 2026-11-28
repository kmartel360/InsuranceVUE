import { afterEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import { policyRewriteApi } from "@/services/policyRewriteApi";
import RewriteDocumentActions from "./RewriteDocumentActions.vue";
import RewriteGenerateDocumentDialog from "./RewriteGenerateDocumentDialog.vue";
import RewriteLiabilitySlipsDialog from "./RewriteLiabilitySlipsDialog.vue";
import RewriteAutoBinderDialog from "./RewriteAutoBinderDialog.vue";
import RewriteHomeBinderDialog from "./RewriteHomeBinderDialog.vue";
import RewriteCommercialLiabilityCertDialog from "./RewriteCommercialLiabilityCertDialog.vue";
import RewriteAutoQuoteEmailDialog from "./RewriteAutoQuoteEmailDialog.vue";
import { documentContextForQuote } from "../services/documentGeneration";

const mocks = vi.hoisted(() => ({
  downloadNative: vi.fn(),
}));
vi.mock("@/utils/native", () => ({ downloadNative: mocks.downloadNative }));

let wrapper: VueWrapper;
const propsOf = <T>(found: VueWrapper) => found.props() as T;
afterEach(() => {
  wrapper?.unmount();
  vi.restoreAllMocks();
  mocks.downloadNative.mockReset();
});
function open(
  compact = false,
  context: ReturnType<typeof documentContextForQuote> = {
    contractType: "auto",
    lineOfBusinessId: 2,
  },
  extra: {
    quoteProposal?: boolean;
    autoBinder?: boolean;
    homeBinder?: boolean;
    commercialLiabilityCert?: boolean;
    menuMode?: boolean;
    initialSourceKey?: string;
  } = {},
) {
  wrapper = mount(RewriteDocumentActions, {
    props: {
      customerCode: "123456",
      quoteId: 9,
      context,
      liabilitySlips: !compact,
      autoBinder: extra.autoBinder ?? false,
      homeBinder: extra.homeBinder ?? false,
      commercialLiabilityCert: extra.commercialLiabilityCert ?? false,
      menuMode: extra.menuMode ?? false,
      quoteProposal: extra.quoteProposal ?? false,
      compact,
      initialSourceKey: extra.initialSourceKey ?? "revision:11",
    },
    global: {
      plugins: [PrimeVue],
      stubs: {
        RewriteGenerateDocumentDialog: true,
        RewriteLiabilitySlipsDialog: true,
        RewriteAutoBinderDialog: true,
        RewriteHomeBinderDialog: true,
        RewriteCommercialLiabilityCertDialog: true,
        RewriteAutoQuoteEmailDialog: true,
      },
    },
  });
}
it("opens both toolbar workflows for the same policy and source and forwards generated documents", async () => {
  open();
  await wrapper.get('button[aria-label="Liability slips"]').trigger("click");
  expect(
    propsOf<{ quoteId: number; initialSourceKey: string }>(
      wrapper.findComponent(RewriteLiabilitySlipsDialog),
    ),
  ).toMatchObject({ quoteId: 9, initialSourceKey: "revision:11" });
  await wrapper.get('button[aria-label="Generate document"]').trigger("click");
  const dialog = wrapper.findComponent(RewriteGenerateDocumentDialog);
  expect(
    propsOf<{ contractType: string; lineOfBusinessId: number; previewOnSuccess: boolean }>(dialog),
  ).toMatchObject({ contractType: "auto", lineOfBusinessId: 2, previewOnSuccess: true });
  dialog.vm.$emit("generated", { id: 77 });
  expect(wrapper.emitted("generated")).toEqual([[{ id: 77 }]]);
});
it("uses the same generation workflow from a compact table action", async () => {
  open(true);
  expect(wrapper.find('button[aria-label="Liability slips"]').exists()).toBe(false);
  await wrapper.get('button[aria-label="Generate document"]').trigger("click");
  expect(wrapper.findComponent(RewriteGenerateDocumentDialog).exists()).toBe(true);
});
it("does not offer a wrong template source when a form pin is missing", () => {
  expect(
    documentContextForQuote({
      contract_type: "form",
      line_of_business_id: 2,
      contract_data: {},
    }),
  ).toBeNull();
  const pinned = documentContextForQuote({
    contract_type: "form",
    line_of_business_id: 2,
    contract_data: { form_id: 4, form_version: 3 },
  });
  expect(pinned).toEqual({ contractType: "form", lineOfBusinessId: 2, formId: 4, formVersion: 3 });
  open(true, pinned);
  expect(
    wrapper.get('button[aria-label="Generate document"]').attributes("disabled"),
  ).toBeUndefined();
});
it("disables generation for an unresolved source and closes dialogs when the account changes", async () => {
  open(true, null);
  expect(
    wrapper.get('button[aria-label="Generate document"]').attributes("disabled"),
  ).toBeDefined();
  await wrapper.setProps({ context: { contractType: "home", lineOfBusinessId: 3 } });
  await wrapper.get('button[aria-label="Generate document"]').trigger("click");
  await wrapper.setProps({ customerCode: "654321" });
  expect(wrapper.findComponent(RewriteGenerateDocumentDialog).exists()).toBe(false);
});
it("downloads and emails quote proposals for Auto and Home contracts only", async () => {
  const blob = new Blob(["%PDF-1.4"], { type: "application/pdf" });
  const autoDownload = vi
    .spyOn(policyRewriteApi, "downloadAutoQuoteProposal")
    .mockResolvedValue({ blob, filename: "Auto Quote Proposal - ARIB608821PA.pdf" });
  const homeDownload = vi
    .spyOn(policyRewriteApi, "downloadHomeQuoteProposal")
    .mockResolvedValue({ blob, filename: "Home Quote Proposal - ARIB014247HO.pdf" });
  mocks.downloadNative.mockResolvedValue(null);

  open(false, { contractType: "auto", lineOfBusinessId: 2 }, { quoteProposal: true, initialSourceKey: "quote" });
  await wrapper.get('button[aria-label="Quote proposal"]').trigger("click");
  await flushPromises();
  expect(autoDownload).toHaveBeenCalledWith("123456", 9, { saved_quote: true });
  expect(mocks.downloadNative).toHaveBeenCalledWith("Auto Quote Proposal - ARIB608821PA.pdf", blob);

  await wrapper.setProps({ initialSourceKey: "revision:11" });
  await wrapper.get('button[aria-label="Quote proposal"]').trigger("click");
  await flushPromises();
  expect(autoDownload).toHaveBeenLastCalledWith("123456", 9, { revision_id: 11 });

  await wrapper.get('button[aria-label="Email quote proposal"]').trigger("click");
  expect(
    propsOf<{ quoteId: number; contractType: string; initialSourceKey: string }>(
      wrapper.findComponent(RewriteAutoQuoteEmailDialog),
    ),
  ).toMatchObject({ quoteId: 9, contractType: "auto", initialSourceKey: "revision:11" });

  await wrapper.setProps({
    context: { contractType: "home", lineOfBusinessId: 3 },
    initialSourceKey: "quote",
  });
  await wrapper.get('button[aria-label="Quote proposal"]').trigger("click");
  await flushPromises();
  expect(homeDownload).toHaveBeenCalledWith("123456", 9, { saved_quote: true });
  expect(mocks.downloadNative).toHaveBeenLastCalledWith(
    "Home Quote Proposal - ARIB014247HO.pdf",
    blob,
  );
  await wrapper.get('button[aria-label="Email quote proposal"]').trigger("click");
  expect(
    propsOf<{ quoteId: number; contractType: string; initialSourceKey: string }>(
      wrapper.findComponent(RewriteAutoQuoteEmailDialog),
    ),
  ).toMatchObject({ quoteId: 9, contractType: "home", initialSourceKey: "quote" });

  await wrapper.setProps({ context: { contractType: "commercial", lineOfBusinessId: 4 } });
  expect(wrapper.find('button[aria-label="Quote proposal"]').exists()).toBe(false);
  expect(wrapper.find('button[aria-label="Email quote proposal"]').exists()).toBe(false);
});
it("opens the auto binder dialog for Auto contracts only and forwards generated documents", async () => {
  open(false, { contractType: "auto", lineOfBusinessId: 2 }, { autoBinder: true });
  await wrapper.get('button[aria-label="Auto binder"]').trigger("click");
  const dialog = wrapper.findComponent(RewriteAutoBinderDialog);
  expect(
    propsOf<{ quoteId: number; initialSourceKey: string }>(dialog),
  ).toMatchObject({ quoteId: 9, initialSourceKey: "revision:11" });
  dialog.vm.$emit("generated", { id: 88 });
  expect(wrapper.emitted("generated")).toEqual([[{ id: 88 }]]);

  await wrapper.setProps({ context: { contractType: "home", lineOfBusinessId: 3 } });
  expect(wrapper.find('button[aria-label="Auto binder"]').exists()).toBe(false);
});
it("opens the home binder dialog for Home contracts only and forwards generated documents", async () => {
  open(false, { contractType: "home", lineOfBusinessId: 3 }, { homeBinder: true });
  await wrapper.get('button[aria-label="Home binder"]').trigger("click");
  const dialog = wrapper.findComponent(RewriteHomeBinderDialog);
  expect(
    propsOf<{ quoteId: number; initialSourceKey: string }>(dialog),
  ).toMatchObject({ quoteId: 9, initialSourceKey: "revision:11" });
  dialog.vm.$emit("generated", { id: 91 });
  expect(wrapper.emitted("generated")).toEqual([[{ id: 91 }]]);

  await wrapper.setProps({ context: { contractType: "auto", lineOfBusinessId: 2 } });
  expect(wrapper.find('button[aria-label="Home binder"]').exists()).toBe(false);
});
it("opens the commercial liability certificate dialog for Commercial contracts only and forwards generated documents", async () => {
  open(
    false,
    { contractType: "commercial", lineOfBusinessId: 5 },
    { commercialLiabilityCert: true },
  );
  await wrapper.get('button[aria-label="Certificate of liability"]').trigger("click");
  const dialog = wrapper.findComponent(RewriteCommercialLiabilityCertDialog);
  expect(
    propsOf<{ quoteId: number; initialSourceKey: string }>(dialog),
  ).toMatchObject({ quoteId: 9, initialSourceKey: "revision:11" });
  dialog.vm.$emit("generated", { id: 105 });
  expect(wrapper.emitted("generated")).toEqual([[{ id: 105 }]]);

  await wrapper.setProps({ context: { contractType: "auto", lineOfBusinessId: 2 } });
  expect(wrapper.find('button[aria-label="Certificate of liability"]').exists()).toBe(false);
});
