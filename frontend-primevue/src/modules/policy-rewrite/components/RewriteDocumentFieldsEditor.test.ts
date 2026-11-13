import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Select from "primevue/select";
import Button from "primevue/button";
import RadioButton from "primevue/radiobutton";
import type {
  RewriteDocumentInputField,
  RewritePdfField,
} from "@/services/policyRewriteDocumentsApi";
import {
  documentFieldKind,
  mappingRows,
  type MappingRow,
} from "../services/documentTemplateEditor";
import RewriteDocumentFieldsEditor from "./RewriteDocumentFieldsEditor.vue";
import RewriteDocumentInputs from "./RewriteDocumentInputs.vue";
import RewriteTemplateInputFieldsEditor from "./RewriteTemplateInputFieldsEditor.vue";

type Assignment = {
  rows: MappingRow[];
  inputs: RewriteDocumentInputField[];
  blankFields: string[];
};
const product: RewritePdfField = {
  name: "Product",
  type: "Button",
  radio: true,
  options: ["Off", "Property", "Auto", "IRCA"],
  pages: [1],
  warnings: [],
};
let wrapper: VueWrapper;
beforeEach(() => {
  let time = Date.now();
  vi.spyOn(Date, "now").mockImplementation(() => ++time);
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener() {},
    removeEventListener() {},
  }));
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
});
afterEach(() => {
  wrapper?.unmount();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});
function open() {
  wrapper = mount(RewriteDocumentFieldsEditor, {
    props: {
      mode: "data",
      rows: mappingRows("pdf_form", ["Policy Number", "Product", "Bank Number"], {}),
      inputFields: [],
      blankFields: [],
      fileType: "pdf_form",
      purpose: "insurer_form",
      catalogue: [],
      pdfFields: [product],
    },
    global: { plugins: [PrimeVue], directives: { tooltip: {} } },
  });
}
async function applyChange() {
  const [change] = wrapper.emitted("change")!.at(-1) as [Assignment];
  await wrapper.setProps({
    rows: change.rows,
    inputFields: change.inputs,
    blankFields: change.blankFields,
  });
  await flushPromises();
  return change;
}
async function assign(target: string, value: string) {
  const select = wrapper
    .findAllComponents(Select)
    .find(
      (item) => item.find('[role="combobox"]').attributes("aria-label") === `How to fill ${target}`,
    )!;
  select.vm.$emit("update:modelValue", value);
  return applyChange();
}

describe("document-first assignments", () => {
  it("creates and connects one radio question using actual PDF export values, not Off", async () => {
    open();
    const change = await assign("Product", "input");
    expect(change.rows.find((row) => row.target === "Product")?.source).toBe("input.product");
    expect(change.inputs).toEqual([
      expect.objectContaining({
        key: "product",
        type: "choice",
        options: [
          { label: "Property", value: "Property" },
          { label: "Auto", value: "Auto" },
          { label: "IRCA", value: "IRCA" },
        ],
      }),
    ]);
    await assign("Product", "input");
    expect(
      (wrapper.props() as { inputFields: RewriteDocumentInputField[] }).inputFields,
    ).toHaveLength(1);
    const bank = await assign("Bank Number", "input");
    expect(bank.inputs[1]?.type).toBe("text");
  });

  it("keeps an incomplete saved-data assignment when moving between tabs", async () => {
    open();
    await wrapper.setProps({ mode: "input" });
    const change = await assign("Policy Number", "data");
    await wrapper.setProps({ mode: "data" });
    expect(documentFieldKind(change.rows[0]!, [])).toBe("data");
    expect(wrapper.text()).toContain("Choose the saved data field to use.");
  });

  it("removes the question when its last PDF field is reclassified and remembers explicit blanks", async () => {
    open();
    await assign("Bank Number", "input");
    const change = await assign("Bank Number", "blank");
    expect(change.inputs).toEqual([]);
    expect(change.blankFields).toEqual(["Bank Number"]);
    expect(change.rows.find((row) => row.target === "Bank Number")?.source).toBeNull();
    const data = await assign("Bank Number", "data");
    expect(data.blankFields).toEqual([]);
  });

  it("previews the same grouped questions with readable labels while keeping export values separate", async () => {
    open();
    await assign("Product", "input");
    await wrapper.setProps({ mode: "input" });
    const editor = wrapper.findComponent(RewriteTemplateInputFieldsEditor);
    const [field] = (wrapper.props() as { inputFields: RewriteDocumentInputField[] }).inputFields;
    editor.vm.$emit("update:modelValue", [
      { ...field, section: "Policy details", options: [{ label: "Personal auto", value: "Auto" }] },
    ]);
    await applyChange();
    const button = wrapper
      .findAllComponents(Button)
      .find((item) => item.props("label") === "Preview generation form")!;
    await button.trigger("click");
    expect(wrapper.findComponent(RewriteDocumentInputs).exists()).toBe(true);
    expect(wrapper.find("fieldset legend").text()).toBe("Policy details");
    expect(wrapper.text()).toContain("Personal auto");
    expect(wrapper.findComponent(RadioButton).props("value")).toBe("Auto");
    expect(wrapper.find("fieldset").attributes("disabled")).toBeDefined();
  });
});
