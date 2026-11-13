import { afterEach, expect, it } from "vite-plus/test";
import { mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import RewriteDocumentActions from "./RewriteDocumentActions.vue";
import RewriteGenerateDocumentDialog from "./RewriteGenerateDocumentDialog.vue";
import RewriteLiabilitySlipsDialog from "./RewriteLiabilitySlipsDialog.vue";
import { documentContextForQuote } from "../services/documentGeneration";

let wrapper: VueWrapper;
const propsOf = <T>(found: VueWrapper) => found.props() as T;
afterEach(() => wrapper?.unmount());
function open(
  compact = false,
  context: ReturnType<typeof documentContextForQuote> = {
    contractType: "auto",
    lineOfBusinessId: 2,
  },
) {
  wrapper = mount(RewriteDocumentActions, {
    props: {
      customerCode: "123456",
      quoteId: 9,
      context,
      liabilitySlips: !compact,
      compact,
      initialSourceKey: "revision:11",
    },
    global: {
      plugins: [PrimeVue],
      stubs: { RewriteGenerateDocumentDialog: true, RewriteLiabilitySlipsDialog: true },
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
