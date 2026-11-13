import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import type {
  RewriteDocumentCatalogueField,
  RewriteDocumentFileType,
  RewriteDocumentInputField,
  RewriteDocumentPurpose,
} from "@/services/policyRewriteDocumentsApi";
import type { MappingOptionGroup, MappingRow } from "../services/documentTemplateEditor";
import RewriteTemplateMappingEditor from "./RewriteTemplateMappingEditor.vue";
import PdfRules from "./RewritePdfMappingRules.vue";

const catalogue: RewriteDocumentCatalogueField[] = [
  { path: "policy.policy_number", label: "Policy Number", type: "string", scope: "policy" },
  { path: "policy.effective_date", label: "Effective Date", type: "date", scope: "policy" },
  { path: "contract.drivers", label: "Drivers", type: "array", scope: "policy" },
  { path: "contract.drivers[].first_name", label: "First Name", type: "string", scope: "policy" },
  { path: "contract.drivers[].claims[].date", label: "Date", type: "date", scope: "policy" },
  { path: "change.premium_change", label: "Premium Change", type: "currency", scope: "change" },
];
const bankInput: RewriteDocumentInputField = {
  key: "bank",
  label: "Bank",
  type: "text",
  required: false,
  sensitive: false,
  entity_type: null,
  multiple: false,
};
const row = (target: string, overrides: Partial<MappingRow> = {}): MappingRow => ({
  target,
  source: null,
  items: [],
  unused: false,
  ...overrides,
});

interface EditorProps {
  fileType: RewriteDocumentFileType;
  purpose: RewriteDocumentPurpose;
  catalogue: RewriteDocumentCatalogueField[];
  inputFields: RewriteDocumentInputField[];
  rows: MappingRow[];
  loading: boolean;
  error: string | null;
  disabled: boolean;
}
const defaults: EditorProps = {
  fileType: "docx",
  purpose: "declarations",
  catalogue,
  inputFields: [],
  rows: [],
  loading: false,
  error: null,
  disabled: false,
};

let wrapper: VueWrapper;
beforeEach(() => {
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
});
afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});

function mountEditor(overrides: Partial<EditorProps> = {}) {
  wrapper = mount(RewriteTemplateMappingEditor, {
    props: { ...defaults, ...overrides },
    global: { plugins: [PrimeVue] },
  });
}
const lastRows = (): MappingRow[] => {
  const calls = wrapper.emitted<[MappingRow[]]>("update:rows")!;
  return calls[calls.length - 1][0];
};
const sourceSelect = (index: number) =>
  wrapper
    .findAllComponents(Select)
    .find((select) => select.props("inputId") === `rewrite-map-${index}-source`)!;
const itemInputs = (index: number) =>
  wrapper
    .findAllComponents(InputNumber)
    .filter((input) => String(input.props("inputId")).startsWith(`rewrite-map-${index}-item-`));
const rowText = (target: string) =>
  wrapper
    .findAll("li")
    .find((item) => item.text().includes(target))!
    .text();
const searchBox = () => wrapper.find<HTMLInputElement>("#rewrite-map-search");

describe("RewriteTemplateMappingEditor", () => {
  it("shows actual PDF choices and edits date formatting without losing the source", async () => {
    mountEditor({
      fileType: "pdf_form",
      rows: [row("Birth day", { source: "policy.effective_date" })],
    });
    await wrapper.setProps({
      pdfFields: [
        { name: "Birth day", type: "Text", options: [], radio: false, pages: [2], warnings: [] },
      ],
    });
    expect(wrapper.text()).toContain("Page 2");
    wrapper
      .findComponent(PdfRules)
      .vm.$emit("update:modelValue", { format: "day", blank_if_missing: true });
    expect(lastRows()[0]).toMatchObject({
      source: "policy.effective_date",
      rules: { format: "day", blank_if_missing: true },
    });
  });

  it("lists every field of a Word file and says which variables need a field", () => {
    mountEditor({ rows: [row("insured_name"), row("agent_phone")] });
    expect(wrapper.findAll("li")).toHaveLength(2);
    expect(wrapper.text()).toContain("insured_name");
    expect(wrapper.text()).toContain("Word templates can read");
  });

  it("explains that a PDF field left unmapped stays blank", () => {
    mountEditor({ fileType: "pdf_form", rows: [row("Text1")] });
    expect(wrapper.text()).toContain("Fields left unmapped stay blank");
    expect(wrapper.text()).not.toContain("Word templates can read");
  });

  it("explains an empty file for each file type", () => {
    mountEditor();
    expect(wrapper.text()).toContain("no variables that need a field");
    wrapper.unmount();
    mountEditor({ fileType: "pdf_form" });
    expect(wrapper.text()).toContain("no fillable fields");
  });

  it("offers the catalogue by group for the purpose, plus the template's own inputs", () => {
    mountEditor({ rows: [row("x")], inputFields: [bankInput] });
    const groups = sourceSelect(0).props("options") as MappingOptionGroup[];
    expect(groups.map((group) => group.label)).toEqual(["Policy", "Drivers", "One-off inputs"]);
    const paths = groups.flatMap((group) => group.items.map((item) => item.path));
    expect(paths).toContain("contract.drivers[].claims[].date");
    expect(paths).toContain("input.bank");
    expect(paths).not.toContain("contract.drivers");
    expect(paths).not.toContain("change.premium_change");
  });

  it("offers change fields to a change letter", () => {
    mountEditor({ purpose: "change_letter", rows: [row("x")] });
    const groups = sourceSelect(0).props("options") as MappingOptionGroup[];
    expect(groups.map((group) => group.label)).toContain("Policy change");
  });

  it("lets the options be searched by name or by path", () => {
    mountEditor({ rows: [row("x")] });
    expect(sourceSelect(0).props("filter")).toBe(true);
    expect(sourceSelect(0).props("filterFields")).toEqual(["label", "path"]);
  });

  it("maps a deductible for the vehicle chosen at generation without an asset index", () => {
    const helper: RewriteDocumentCatalogueField = {
      path: "selected_vehicle.liability_limit",
      label: "Liability Limit (helper)",
      type: "currency",
      scope: "policy",
    };
    const deductible: RewriteDocumentCatalogueField = {
      ...helper,
      path: "selected_vehicle.collision_deductible",
      label: "Collision Deductible (helper)",
    };
    mountEditor({ catalogue: [...catalogue, helper, deductible], rows: [row("Collision")] });
    expect(wrapper.find("details").text()).toContain("No vehicle number or coverage row number");
    expect(wrapper.find("details").text()).toContain(
      "Amounts stay blank unless the coverage is included",
    );
    expect(wrapper.find("details").text()).toContain("Combined Names");
    sourceSelect(0).vm.$emit("update:modelValue", deductible.path);
    expect(lastRows()).toEqual([row("Collision", { source: deductible.path, items: [] })]);
  });

  it("does not show Auto-specific guidance for another document source", () => {
    mountEditor({ rows: [row("PolicyNo")] });
    expect(wrapper.find("details").exists()).toBe(false);
  });

  it("starts every repeated level on item 1 when a field is chosen, leaving other rows alone", () => {
    mountEditor({ rows: [row("a"), row("b")] });
    sourceSelect(1).vm.$emit("update:modelValue", "contract.drivers[].first_name");
    expect(lastRows()).toEqual([
      row("a"),
      row("b", { source: "contract.drivers[].first_name", items: [1] }),
    ]);
  });

  it("unmaps a row when its choice is cleared", () => {
    mountEditor({ rows: [row("a", { source: "policy.policy_number" })] });
    sourceSelect(0).vm.$emit("update:modelValue", null);
    expect(lastRows()).toEqual([row("a")]);
  });

  it("names the chosen field with its group", () => {
    mountEditor({
      rows: [
        row("driver_first", { source: "contract.drivers[].first_name", items: [1] }),
        row("bank_account", { source: "input.bank" }),
        row("empty_one"),
      ],
      inputFields: [bankInput],
    });
    expect(rowText("driver_first")).toContain("Drivers › First Name");
    expect(rowText("bank_account")).toContain("One-off inputs › Bank");
    expect(rowText("empty_one")).toContain("Choose a field");
  });

  it("asks for one item number per repeated level", () => {
    mountEditor({
      rows: [row("claim_date", { source: "contract.drivers[].claims[].date", items: [2, 1] })],
    });
    const inputs = itemInputs(0);
    expect(inputs.map((input) => input.props("modelValue"))).toEqual([2, 1]);
    expect(inputs.map((input) => input.props("ariaLabel"))).toEqual([
      "Drivers number for claim_date",
      "Claims number for claim_date",
    ]);
    expect(rowText("claim_date")).toContain("Drivers #");
    expect(rowText("claim_date")).toContain("Claims #");
    inputs[1].vm.$emit("update:modelValue", 3);
    expect(lastRows()[0].items).toEqual([2, 3]);
    inputs[0].vm.$emit("update:modelValue", null);
    expect(lastRows()[0].items).toEqual([null, 1]);
  });

  it("asks for no item number when the field is a single value", () => {
    mountEditor({ rows: [row("a", { source: "policy.policy_number" })] });
    expect(itemInputs(0)).toHaveLength(0);
  });

  describe("row hints", () => {
    it("warns that a Word variable without a field fails generation", () => {
      mountEditor({ rows: [row("insured_name")] });
      expect(rowText("insured_name")).toContain(
        "Needs a field. Generating fails while this variable is unmapped.",
      );
    });

    it("says a PDF field without a choice stays blank", () => {
      mountEditor({ fileType: "pdf_form", rows: [row("Text1")] });
      expect(rowText("Text1")).toContain("Left blank in the generated PDF.");
    });

    it("asks only for the item numbers still missing", () => {
      mountEditor({
        rows: [
          row("needs_driver", { source: "contract.drivers[].first_name", items: [null] }),
          row("needs_both", { source: "contract.drivers[].claims[].date", items: [null, null] }),
          row("needs_claim", { source: "contract.drivers[].claims[].date", items: [1, null] }),
        ],
      });
      expect(rowText("needs_driver")).toContain("Enter the Drivers number.");
      expect(rowText("needs_both")).toContain("Enter the Drivers and Claims numbers.");
      expect(rowText("needs_claim")).toContain("Enter the Claims number.");
    });

    it("names a saved field the template can no longer use", () => {
      mountEditor({ rows: [row("stale_field", { source: "contract.gone[].value", items: [1] })] });
      expect(rowText("stale_field")).toContain(
        "contract.gone[].value is not available for this template. Choose another field.",
      );
      expect(rowText("stale_field")).toContain("Choose a field");
    });

    it("notes a mapping for a field the file no longer has", () => {
      mountEditor({ rows: [row("old_field", { source: "policy.policy_number", unused: true })] });
      expect(rowText("old_field")).toContain(
        "No longer in the file. This mapping is removed when you save.",
      );
    });

    it("shows no hint for a complete mapping", () => {
      mountEditor({ rows: [row("mapped_field", { source: "policy.policy_number" })] });
      const text = rowText("mapped_field");
      expect(text).not.toContain("Needs a field");
      expect(text).not.toContain("Enter the");
      expect(text).not.toContain("not available");
      expect(text).not.toContain("No longer");
    });
  });

  it("counts the fields mapped, leaving out mappings the file no longer has", () => {
    mountEditor({
      rows: [
        row("a", { source: "policy.policy_number" }),
        row("b"),
        row("c", { source: "contract.drivers[].first_name", items: [null] }),
        row("old", { source: "policy.policy_number", unused: true }),
      ],
    });
    expect(wrapper.text()).toContain("1 of 3 fields mapped");
  });

  it("says field, not fields, for a single one", () => {
    mountEditor({ rows: [row("a", { source: "policy.policy_number" })] });
    expect(wrapper.text()).toContain("1 of 1 field mapped");
  });

  it("shows placeholders instead of rows while the catalogue loads", () => {
    mountEditor({ loading: true, rows: [row("a")] });
    expect(wrapper.findAllComponents(Skeleton).length).toBeGreaterThan(0);
    expect(wrapper.findAll("li")).toHaveLength(0);
  });

  it("shows why the catalogue could not load, with no rows to mislead", () => {
    mountEditor({ error: "Could not load the field catalogue.", rows: [row("a")] });
    expect(wrapper.text()).toContain("Could not load the field catalogue.");
    expect(wrapper.findAll("li")).toHaveLength(0);
  });

  describe("finding a field in a long list", () => {
    const longList = () =>
      Array.from({ length: 9 }, (_, index) => row(index === 8 ? "Agent Phone" : `field_${index}`));

    it("offers no search for a short list", () => {
      mountEditor({ rows: longList().slice(0, 8) });
      expect(wrapper.findAllComponents(InputText)).toHaveLength(0);
    });

    it("filters rows by field name, ignoring case on both sides", async () => {
      mountEditor({ rows: longList() });
      await searchBox().setValue("PHONE");
      expect(wrapper.findAll("li")).toHaveLength(1);
      expect(rowText("Agent Phone")).toContain("Agent Phone");
    });

    it("says when nothing matches", async () => {
      mountEditor({ rows: longList() });
      await searchBox().setValue("zzz");
      expect(wrapper.findAll("li")).toHaveLength(0);
      expect(wrapper.text()).toContain("No fields match");
    });

    it("changes the row it was shown for, not the one at that position in the list", async () => {
      mountEditor({ rows: longList() });
      await searchBox().setValue("phone");
      sourceSelect(8).vm.$emit("update:modelValue", "policy.policy_number");
      const rows = lastRows();
      expect(rows).toHaveLength(9);
      expect(rows[8]).toEqual(row("Agent Phone", { source: "policy.policy_number", items: [] }));
      expect(rows.slice(0, 8).every((item) => item.source === null)).toBe(true);
    });
  });

  it("disables every control while the page is saving", () => {
    mountEditor({
      rows: [row("claim_date", { source: "contract.drivers[].claims[].date", items: [1, 1] })],
      disabled: true,
    });
    expect(sourceSelect(0).props("disabled")).toBe(true);
    expect(itemInputs(0).every((input) => input.props("disabled") === true)).toBe(true);
  });
});
