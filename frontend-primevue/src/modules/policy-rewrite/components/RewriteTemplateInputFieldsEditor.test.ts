import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Checkbox from "primevue/checkbox";
import Select from "primevue/select";
import type { RewriteDocumentInputField } from "@/services/policyRewriteDocumentsApi";
import RewriteTemplateInputFieldsEditor from "./RewriteTemplateInputFieldsEditor.vue";

const input = (overrides: Partial<RewriteDocumentInputField> = {}): RewriteDocumentInputField => ({
  key: "bank",
  label: "Bank",
  type: "text",
  required: false,
  sensitive: false,
  entity_type: null,
  multiple: false,
  ...overrides,
});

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

function mountEditor(modelValue: RewriteDocumentInputField[], props: { disabled?: boolean } = {}) {
  wrapper = mount(RewriteTemplateInputFieldsEditor, {
    props: { modelValue, ...props },
    global: { plugins: [PrimeVue], directives: { tooltip: {} } },
  });
}
const lastEmit = (): RewriteDocumentInputField[] => {
  const calls = wrapper.emitted<[RewriteDocumentInputField[]]>("update:modelValue")!;
  return calls[calls.length - 1][0];
};
const field = (index: number, part: string) =>
  wrapper.find<HTMLInputElement>(`#rewrite-input-${index}-${part}`);
const select = (index: number) =>
  wrapper
    .findAllComponents(Select)
    .find((item) => item.props("inputId") === `rewrite-input-${index}-type`)!;
const checkbox = (index: number, part: string) =>
  wrapper
    .findAllComponents(Checkbox)
    .find((item) => item.props("inputId") === `rewrite-input-${index}-${part}`);
const button = (label: string) =>
  wrapper
    .findAll("button")
    .find((item) => item.attributes("aria-label") === label || item.text() === label)!;

describe("RewriteTemplateInputFieldsEditor", () => {
  it("explains an empty list and appends a blank text input", async () => {
    mountEditor([]);
    expect(wrapper.text()).toContain("asks for nothing");
    await button("Add input").trigger("click");
    expect(lastEmit()).toEqual([
      {
        key: "",
        label: "",
        type: "text",
        required: false,
        sensitive: false,
        entity_type: null,
        multiple: false,
      },
    ]);
  });

  it("reflects each input and keeps edits to one input out of the others", async () => {
    mountEditor([input(), input({ key: "holder", label: "Holder" })]);
    expect(field(0, "label").element.value).toBe("Bank");
    expect(field(1, "key").element.value).toBe("holder");
    await field(1, "label").setValue("Certificate holder");
    expect(lastEmit()).toEqual([input(), input({ key: "holder", label: "Certificate holder" })]);
  });

  it("fills an empty key from the label when the label is left", async () => {
    mountEditor([input({ key: "", label: "Bank account" })]);
    await field(0, "label").trigger("blur");
    expect(lastEmit()[0].key).toBe("bank_account");
  });

  it("makes the suggested key unique among the other inputs", async () => {
    mountEditor([input(), input({ key: "", label: "Bank" })]);
    await field(1, "label").trigger("blur");
    expect(lastEmit()[1].key).toBe("bank_2");
  });

  it("never rewrites a key that is already set, so saved mappings keep working", async () => {
    mountEditor([input({ key: "acct", label: "Bank account" })]);
    await field(0, "label").setValue("Bank account number");
    await field(0, "label").trigger("blur");
    const keys = wrapper
      .emitted<[RewriteDocumentInputField[]]>("update:modelValue")!
      .map((call) => call[0][0].key);
    expect(keys.every((key) => key === "acct")).toBe(true);
  });

  it("keeps the type-specific settings consistent when the type changes", async () => {
    mountEditor([input({ sensitive: true })]);
    select(0).vm.$emit("update:modelValue", "entity");
    expect(lastEmit()[0]).toMatchObject({
      type: "entity",
      entity_type: "additional_interest",
      sensitive: false,
      multiple: false,
    });
  });

  it("offers masking only for text inputs", async () => {
    mountEditor([input(), input({ key: "start", label: "Start", type: "date" })]);
    expect(checkbox(0, "sensitive")).toBeDefined();
    expect(checkbox(1, "sensitive")).toBeUndefined();
    checkbox(0, "sensitive")!.vm.$emit("update:modelValue", true);
    expect(lastEmit()[0].sensitive).toBe(true);
    checkbox(0, "required")!.vm.$emit("update:modelValue", true);
    expect(lastEmit()[0].required).toBe(true);
  });

  it("removes and reorders inputs", async () => {
    const a = input({ key: "a", label: "A" });
    const b = input({ key: "b", label: "B" });
    const c = input({ key: "c", label: "C" });
    mountEditor([a, b, c]);
    await button("Move B down").trigger("click");
    expect(lastEmit()).toEqual([a, c, b]);
    await button("Move B up").trigger("click");
    expect(lastEmit()).toEqual([b, a, c]);
    await button("Remove B").trigger("click");
    expect(lastEmit()).toEqual([a, c]);
  });

  it("cannot move the first input up or the last one down", () => {
    mountEditor([input({ key: "a", label: "A" }), input({ key: "b", label: "B" })]);
    expect(button("Move A up").attributes("disabled")).toBeDefined();
    expect(button("Move A down").attributes("disabled")).toBeUndefined();
    expect(button("Move B down").attributes("disabled")).toBeDefined();
  });

  it("shows what is wrong with a key or label", () => {
    mountEditor([input(), input({ label: "Again" }), input({ key: "", label: "" })]);
    const text = wrapper.text();
    expect(text).toContain("Keys must be unique.");
    expect(text).toContain("Enter a key.");
    expect(text).toContain("Enter a label.");
    expect(field(1, "key").attributes("aria-invalid")).toBe("true");
    expect(field(0, "key").attributes("aria-invalid")).not.toBe("true");
  });

  it("shows how a Word template reads each input", () => {
    mountEditor([
      input(),
      input({ key: "holder", label: "Holder", type: "entity", entity_type: "additional_interest" }),
      input({ key: "", label: "Unnamed" }),
    ]);
    const text = wrapper.text();
    expect(text).toContain("{{ input.bank }}");
    expect(text).toContain("{{ input.holder.name }}");
    expect(text).not.toContain("{{ input. }}");
  });

  it("stops adding at the limit", () => {
    mountEditor(
      Array.from({ length: 100 }, (_, index) => input({ key: `k${index}`, label: `K ${index}` })),
    );
    expect(button("Add input").attributes("disabled")).toBeDefined();
  });

  it("disables every control while the page is saving", () => {
    mountEditor([input()], { disabled: true });
    expect(button("Add input").attributes("disabled")).toBeDefined();
    expect(button("Remove Bank").attributes("disabled")).toBeDefined();
    expect(field(0, "label").attributes("disabled")).toBeDefined();
    expect(select(0).props("disabled")).toBe(true);
    expect(checkbox(0, "required")!.props("disabled")).toBe(true);
  });

  it("groups inputs by section, supports drag-and-drop across sections, and keeps new sections in place", async () => {
    const a = input({ key: "a", label: "First" });
    const b = input({ key: "b", label: "Second" });
    const c = input({ key: "c", label: "Third", section: "Footer" });
    mountEditor([a, b, c]);

    // Putting the first item of the unsectioned group into a new section places it BEFORE the remaining items (not at the bottom)
    await field(0, "section").setValue("Header");
    await field(0, "section").trigger("blur");
    expect(lastEmit().map((f) => [f.key, f.section ?? ""])).toEqual([
      ["a", "Header"],
      ["b", ""],
      ["c", "Footer"],
    ]);

    // Dragging question "b" (index 1) onto question "c" (index 2, in "Footer") moves it into "Footer"
    const headers = wrapper.findAll("li > div[draggable='true']");
    await headers[1]!.trigger("dragstart");
    const items = wrapper.findAll("li");
    await items[2]!.trigger("dragover", { clientY: 0 });
    await items[2]!.trigger("drop");
    expect(lastEmit().map((f) => [f.key, f.section ?? ""])).toEqual([
      ["a", ""],
      ["b", "Footer"],
      ["c", "Footer"],
    ]);
  });

  it("reorders entire sections together", async () => {
    const a = input({ key: "a", label: "A", section: "Bank" });
    const b = input({ key: "b", label: "B", section: "Bank" });
    const c = input({ key: "c", label: "C", section: "Holder" });
    mountEditor([a, b, c]);

    await button("Move section Bank down").trigger("click");
    expect(lastEmit().map((f) => f.key)).toEqual(["c", "a", "b"]);
  });

  it("places a single standalone field above a section via drag-and-drop without forcing a section", async () => {
    const a = input({ key: "a", label: "First", section: "Down payment" });
    const b = input({ key: "b", label: "Second", section: "Down payment" });
    mountEditor([a, b]);

    // Drag "Second" out of "Down payment" to top-level slot 0 (above the section)
    const headers = wrapper.findAll("li > div[draggable='true']");
    await headers[1]!.trigger("dragstart");
    const topSlot = wrapper.find("[data-testid='top-drop-slot-0']");
    await topSlot.trigger("dragover");
    await topSlot.trigger("drop");

    expect(lastEmit().map((f) => [f.key, f.section ?? ""])).toEqual([
      ["b", ""],
      ["a", "Down payment"],
    ]);
  });

  it("lets a standalone field move above a section with arrows and pops section edge items out cleanly", async () => {
    const a = input({ key: "a", label: "Bank", section: "Banking" });
    const b = input({ key: "b", label: "Transit", section: "Banking" });
    const c = input({ key: "c", label: "Note" });
    mountEditor([a, b, c]);

    // Clicking "Move Note up" moves standalone "Note" directly above the entire "Banking" section
    await button("Move Note up").trigger("click");
    expect(lastEmit().map((f) => [f.key, f.section ?? ""])).toEqual([
      ["c", ""],
      ["a", "Banking"],
      ["b", "Banking"],
    ]);

    // Clicking "Move Bank up" on the first item of "Banking" pops it standalone above "Banking"
    await button("Move Bank up").trigger("click");
    expect(lastEmit().map((f) => [f.key, f.section ?? ""])).toEqual([
      ["a", ""],
      ["b", "Banking"],
      ["c", ""],
    ]);
  });

  it("commits a drop cleanly even when released on the outer container after hovering a drop slot", async () => {
    const a = input({ key: "a", label: "One", section: "Sec A" });
    const b = input({ key: "b", label: "Two", section: "Sec B" });
    mountEditor([a, b]);

    const headers = wrapper.findAll("li > div[draggable='true']");
    await headers[1]!.trigger("dragstart");
    await wrapper.find("[data-testid='top-drop-slot-0']").trigger("dragover");
    // Simulate releasing the mouse slightly off-target on the parent wrapper
    await wrapper.find("div.relative").trigger("drop");

    expect(lastEmit().map((f) => [f.key, f.section ?? ""])).toEqual([
      ["b", ""],
      ["a", "Sec A"],
    ]);
  });
});
