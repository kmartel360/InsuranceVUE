import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { mount, flushPromises, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Select from "primevue/select";
import InputNumber from "primevue/inputnumber";
import Checkbox from "primevue/checkbox";
import DynamicForm from "./DynamicForm.vue";
import DynamicFormField from "./DynamicFormField.vue";
import DynamicStep from "./DynamicStep.vue";
import DynamicRepeater from "./DynamicRepeater.vue";
import type { FormComponent, FormField } from "@/services/commercialWizardApi";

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
const fields: FormField[] = [
  {
    key: "limit",
    label: "Limit",
    type: "currency",
    group: "limits",
    required: true,
    helper: "Policy limit",
  },
  { key: "included", label: "Included", type: "checkbox", group: "limits" },
  {
    key: "kind",
    label: "Kind",
    type: "select",
    group: "details",
    options: [{ label: "Basic", value: "basic" }],
  },
  {
    key: "note",
    label: "Notes",
    type: "textarea",
    group: "details",
    conditional: { field: "included", operator: "truthy", value: "" },
  },
];
function open(schema: FormComponent["field_schema"], modelValue = {}) {
  wrapper = mount(DynamicForm, { props: { schema, modelValue }, global: { plugins: [PrimeVue] } });
  return wrapper;
}
it("keeps the existing standard layout when omitted or explicitly standard", async () => {
  open({ fields });
  expect(wrapper.find(".grid-cols-12").exists()).toBe(true);
  expect(wrapper.find(".compact-form").exists()).toBe(false);
  await wrapper.setProps({ schema: { fields, layout: "standard" } });
  expect(wrapper.find(".compact-form").exists()).toBe(false);
});
it("renders visible compact fields in bordered groups with inline field styling and hints", () => {
  open({
    layout: "compact",
    fields,
    groups: [
      { key: "limits", label: "Limits" },
      { key: "details", label: "Details" },
    ],
  });
  expect(wrapper.findAll(".compact-form-panel")).toHaveLength(2);
  expect(wrapper.findAll(".compact-form-heading").map((el) => el.text())).toEqual([
    "Limits",
    "Details",
  ]);
  expect(wrapper.findAll(".compact-form-row")).toHaveLength(3);
  expect(wrapper.find("label[for='field-limit']").text()).toContain("*");
  expect(wrapper.text()).toContain("Policy limit");
  expect(wrapper.text()).not.toContain("Notes");
  expect(wrapper.findAll(".compact-field")).toHaveLength(3);
});
it("uses selected preview device for Standard widths without altering runtime classes or values", async () => {
  open(
    { fields: [{ key: "note", label: "Note", type: "text", md: 6, lg: 4, offset: 2 }] },
    { note: "Keep me" },
  );
  const field = () => wrapper.findComponent(DynamicFormField).element.parentElement!;
  expect(field().className).toContain("md:col-span-6");
  await wrapper.setProps({ previewDevice: "mobile" });
  expect(field().className).toContain("col-span-12");
  expect(field().className).not.toContain("md:");
  expect(field().className).not.toContain("col-start-2");
  await wrapper.setProps({ previewDevice: "desktop" });
  expect(field().className).toContain("col-span-4");
  expect(field().className).toContain("col-start-2");
  expect(wrapper.find("input").element.value).toBe("Keep me");
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
  await wrapper.setProps({ previewDevice: undefined });
  expect(field().className).toContain("md:col-span-6");
  expect(field().className).toContain("lg:col-span-4");
});
it.each([
  ["#f0f9ff", "#000000"],
  ["#152638", "#ffffff"],
])("keeps labels readable on configured group background %s", (background, foreground) => {
  open({ layout: "compact", fields, groups: [{ key: "limits", label: "Limits", background }] });
  expect(wrapper.find(".compact-form-panel").attributes("style")).toContain(
    `--compact-field-color: ${foreground}`,
  );
});
it("arranges groups in independent left/right columns around full-width panels", async () => {
  const groups = [
    { key: "r1", label: "Right first", placement: "right" as const },
    { key: "l1", label: "Left first", placement: "left" as const },
    { key: "l2", label: "Left second", placement: "left" as const },
    { key: "full", label: "Full width", placement: "full" as const },
    { key: "r2", label: "Right after full", placement: "right" as const },
  ];
  const schema: FormComponent["field_schema"] = {
    layout: "compact",
    compactColumns: "two",
    groups,
    fields: groups.map((group) => ({
      key: group.key,
      label: group.label,
      type: "text",
      group: group.key,
    })),
  };
  open(schema);
  expect(
    wrapper.findAll(".compact-form-lane").map((lane) => ({
      side: lane.classes().find((name) => name.startsWith("compact-form-lane--")),
      groups: lane.findAll("h4").map((heading) => heading.text()),
    })),
  ).toEqual([
    { side: "compact-form-lane--left", groups: ["Left first", "Left second"] },
    { side: "compact-form-lane--right", groups: ["Right first"] },
    { side: "compact-form-lane--full", groups: ["Full width"] },
    { side: "compact-form-lane--left", groups: [] },
    { side: "compact-form-lane--right", groups: ["Right after full"] },
  ]);
  await wrapper.setProps({ schema: { ...schema, compactColumns: "one" } });
  expect(wrapper.find(".compact-form-panels--one").exists()).toBe(true);
  expect(wrapper.findAll("h4").map((heading) => heading.text())).toEqual(
    groups.map((group) => group.label),
  );
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
});
it("keeps automatic layout unchanged but respects placements when columns are Auto", () => {
  open({ layout: "compact", groups: [{ key: "limits", placement: "right" }], fields });
  expect(wrapper.find(".compact-form-lane--right").find("label").text()).toContain("Limit");
  expect(wrapper.find(".compact-form-lane--left").find("label").text()).toContain("Kind");
});
it("keeps a single ungrouped panel intact rather than splitting fields arbitrarily", () => {
  open({
    layout: "compact",
    compactColumns: "two",
    fields: [
      { key: "a", label: "A", type: "text" },
      { key: "b", label: "B", type: "text" },
    ],
  });
  expect(wrapper.findAll(".compact-form-panel")).toHaveLength(1);
  expect(
    wrapper
      .find(".compact-form-lane--left")
      .findAll("label")
      .map((el) => el.text()),
  ).toEqual(["A", "B"]);
  expect(wrapper.find(".compact-form-lane--right").text()).toBe("");
});
it("orders multiple groups within each column without changing field data or Standard layout", async () => {
  const schema: FormComponent["field_schema"] = {
    layout: "compact",
    compactColumns: "two",
    groups: [
      { key: "a", label: "A", placement: "left", order: 2 },
      { key: "b", label: "B", placement: "left", order: 0 },
      { key: "c", label: "C", placement: "right", order: 3 },
      { key: "d", label: "D", placement: "right", order: 1 },
    ],
    fields: ["a", "b", "c", "d"].map((key) => ({ key, label: key, type: "text", group: key })),
  };
  open(schema, { a: "Saved" });
  expect(
    wrapper
      .find(".compact-form-lane--left")
      .findAll("h4")
      .map((el) => el.text()),
  ).toEqual(["B", "A"]);
  expect(
    wrapper
      .find(".compact-form-lane--right")
      .findAll("h4")
      .map((el) => el.text()),
  ).toEqual(["D", "C"]);
  await wrapper.setProps({ schema: { ...schema, compactColumns: "one" } });
  expect(wrapper.findAll("h4").map((el) => el.text())).toEqual(["B", "D", "A", "C"]);
  await wrapper.setProps({ schema: { ...schema, layout: "standard" } });
  expect(wrapper.findAll("label").map((el) => el.text())).toEqual(["a", "b", "c", "d"]);
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
  expect(schema.fields?.map((field) => field.key)).toEqual(["a", "b", "c", "d"]);
});
it.each(["standard", "compact"] as const)(
  "supports both checkbox label positions in %s without changing values",
  async (layout) => {
    const field: FormField = {
      key: "included",
      label: "Included",
      type: "checkbox",
      required: true,
    };
    open({ layout, fields: [field] }, { included: false });
    expect(wrapper.find(".checkbox-label--left").exists()).toBe(false);
    expect(wrapper.find(".checkbox-label--right").exists()).toBe(false);
    for (const position of ["left", "right"] as const) {
      await wrapper.setProps({
        schema: { layout, fields: [{ ...field, checkboxLabelPosition: position }] },
      });
      expect(
        wrapper.find(`.checkbox-label--${position} .checkbox-option label`).attributes("for"),
      ).toBe("field-included");
      expect(wrapper.find("label").text()).toContain("*");
    }
    expect(wrapper.emitted("update:modelValue")).toBeUndefined();
    wrapper.findComponent(Checkbox).vm.$emit("update:modelValue", true);
    await flushPromises();
    expect(wrapper.emitted("update:modelValue")?.at(-1)).toEqual([{ included: true }]);
  },
);
it("applies checkbox-group label position to every option and preserves selections", async () => {
  open(
    {
      layout: "compact",
      fields: [
        {
          key: "extensions",
          label: "Extensions",
          type: "checkbox_group",
          checkboxLabelPosition: "left",
          options: [
            { label: "First", value: "first" },
            { label: "Second", value: "second" },
          ],
        },
      ],
    },
    { extensions: ["first"] },
  );
  expect(wrapper.findAll(".checkbox-label--left .checkbox-option")).toHaveLength(2);
  expect(wrapper.findAll("label").map((label) => label.attributes("for"))).toEqual([
    "field-extensions-first",
    "field-extensions-second",
  ]);
  wrapper.findAllComponents(Checkbox)[1]!.vm.$emit("update:modelValue", true);
  await flushPromises();
  expect(wrapper.emitted("update:modelValue")?.at(-1)).toEqual([
    { extensions: ["first", "second"] },
  ]);
});
it("does not mutate field configuration or model values when switching layout", async () => {
  const schema = { fields: structuredClone(fields) };
  const original = structuredClone(schema);
  const model = { limit: 0, included: false };
  open(schema, model);
  await wrapper.setProps({ schema: { ...schema, layout: "compact" } });
  await wrapper.setProps({ schema });
  expect(schema).toEqual(original);
  expect(model).toEqual({ limit: 0, included: false });
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
});
it("preserves zero currency and boolean edits in compact mode", async () => {
  open({ layout: "compact", fields }, { limit: null, included: false });
  wrapper.findComponent(InputNumber).vm.$emit("update:modelValue", 0);
  await flushPromises();
  expect(wrapper.emitted("update:modelValue")?.at(-1)).toEqual([{ limit: 0, included: false }]);
  wrapper.findComponent(Checkbox).vm.$emit("update:modelValue", true);
  await flushPromises();
  expect(wrapper.emitted("update:modelValue")?.at(-1)).toEqual([{ limit: null, included: true }]);
});
it("retains conditional visibility, required-if rules and dependent options", async () => {
  const schema: FormComponent["field_schema"] = {
    layout: "compact",
    fields: [
      {
        key: "kind",
        label: "Kind",
        type: "select",
        dependent_options: {
          control_field: "region",
          map: { ON: [{ label: "Ontario", value: "on" }] },
        },
      },
      {
        key: "detail",
        label: "Detail",
        type: "text",
        conditional: { field: "show", operator: "truthy", value: "" },
        required_if: { field: "region", value: "ON" },
      },
    ],
  };
  open(schema, { region: "ON", show: false });
  expect(wrapper.findComponent(Select).props("options")).toEqual([
    { label: "Ontario", value: "on" },
  ]);
  expect(wrapper.find("#field-detail").exists()).toBe(false);
  await wrapper.setProps({ modelValue: { region: "ON", show: true } });
  expect(wrapper.find("#field-detail").exists()).toBe(true);
  expect(wrapper.find("label[for='field-detail']").text()).toContain("*");
});
it("keeps calculated results and nested value updates working in compact mode", async () => {
  open(
    {
      layout: "compact",
      fields: [
        { key: "base", label: "Base", type: "number" },
        { key: "total", label: "Total", type: "calculated", formula: "{base} * 2", prefix: "$" },
        { key: "address.city", label: "City", type: "text" },
      ],
    },
    { base: 2, total: 4, address: { city: "Ottawa" } },
  );
  await wrapper.setProps({ modelValue: { base: 3, total: 4, address: { city: "Ottawa" } } });
  expect(wrapper.text()).toContain("$6.00");
  expect(wrapper.emitted("update:modelValue")?.at(-1)).toEqual([
    { base: 3, total: 6, address: { city: "Ottawa" } },
  ]);
  await wrapper.find("#field-address\\.city").setValue("Toronto");
  expect(wrapper.emitted("update:modelValue")?.at(-1)).toEqual([
    { base: 3, total: 4, address: { city: "Toronto" } },
  ]);
});
it("groups consecutive ungrouped fields without changing field order", () => {
  open({
    layout: "compact",
    fields: [
      { key: "a", label: "A", type: "text" },
      { key: "b", label: "B", type: "text" },
      { key: "c", label: "C", type: "text", group: "named" },
      { key: "d", label: "D", type: "text" },
    ],
  });
  expect(
    wrapper
      .findAll(".compact-form-panel")
      .map((el) => el.findAll("label").map((label) => label.text())),
  ).toEqual([["A", "B"], ["C"], ["D"]]);
});
it.each([false, true])(
  "uses saved Compact in runtime steps (cardWrap=%s) without restyling tables",
  async (cardWrap) => {
    const component: FormComponent = {
      id: 1,
      code: "coverage",
      name: "Coverage",
      section_type: "form",
      is_active: true,
      field_schema: { layout: "compact", fields },
    };
    wrapper = mount(DynamicStep, {
      props: {
        stepConfig: { id: 1 },
        cardWrap,
        preloadedComponents: [
          component,
          {
            ...component,
            id: 2,
            code: "schedule",
            section_type: "table",
            field_schema: { columns: [{ key: "name", label: "Name", type: "text" }] },
          },
        ],
        modelValue: { coverage: { limit: 0 }, schedule: [{ name: "Existing row" }] },
      },
      global: { plugins: [PrimeVue] },
    });
    await flushPromises();
    expect(wrapper.find(".compact-form").exists()).toBe(true);
    expect(wrapper.findAll(".compact-form")).toHaveLength(1);
    expect(wrapper.findComponent(DynamicRepeater).exists()).toBe(true);
    wrapper.findComponent(InputNumber).vm.$emit("update:modelValue", 100);
    await flushPromises();
    expect(wrapper.emitted("update:modelValue")?.at(-1)).toEqual([
      { coverage: { limit: 100 }, schedule: [{ name: "Existing row" }] },
    ]);
  },
);
it.each<FormField["type"]>([
  "text",
  "email",
  "tel",
  "password",
  "number",
  "currency",
  "date",
  "textarea",
  "select",
  "checkbox",
  "switch",
  "checkbox_group",
  "radio",
  "calculated",
  "heading",
  "label",
  "divider",
  "vdivider",
  "break",
])("renders %s fields in compact mode without losing readonly or helper text", (type) => {
  open(
    {
      layout: "compact",
      fields: [
        {
          key: "test",
          label: "Test",
          type,
          readonly: true,
          helper: "Help",
          options: [{ label: "Yes", value: "yes" }],
        },
      ],
    },
    { test: null },
  );
  expect(wrapper.findComponent(DynamicFormField).props()).toMatchObject({ compact: true });
  if (["text", "email", "tel", "password", "number", "currency", "textarea"].includes(type)) {
    expect(wrapper.find("input, textarea").attributes("disabled")).toBeDefined();
    expect(wrapper.text()).toContain("Help");
  }
});
