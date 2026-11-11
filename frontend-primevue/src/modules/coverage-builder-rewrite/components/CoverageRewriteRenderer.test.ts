import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Checkbox from "primevue/checkbox";
import Select from "primevue/select";
import InputNumber from "primevue/inputnumber";
import { nextTick } from "vue";
import type {
  Answers,
  CoverageDefinition,
  CoverageField,
  CoverageGroup,
  SourceContext,
} from "../services/coverageBuilderApi";
import Renderer from "./CoverageRewriteRenderer.vue";
import {
  addressKey,
  blankDraft,
  cellKey,
  includedKey,
  newColumn,
  newField,
  newGroup,
  newRow,
  newSection,
  itemFieldId,
  itemsKey,
  newRowInput,
} from "../services/definition";
let wrapper: VueWrapper;
beforeEach(() =>
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener() {},
    removeEventListener() {},
  })),
);
afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});
function setup() {
  const definition = blankDraft().definition,
    section = newSection(),
    group = newGroup();
  const included = { ...newField(), type: "checkbox" as const, label: "Included", key: "included" };
  const details = {
    ...newField(),
    type: "text" as const,
    label: "Details",
    key: "details",
    required: true,
    show_when: { field_id: included.id, operator: "equals" as const, value: true },
  };
  group.fields.push(included, details);
  section.groups.push(group);
  definition.sections.push(section);
  return { definition, included, details };
}
it("keeps test answers when conditional fields hide and reappear", async () => {
  const { definition, included, details } = setup();
  const answers = { [included.id]: true, [details.id]: "Saved test answer" };
  wrapper = mount(Renderer, {
    props: { definition, modelValue: answers },
    global: { plugins: [PrimeVue] },
  });
  expect(wrapper.find(`input#rewrite-${details.id}`).element).toHaveProperty(
    "value",
    "Saved test answer",
  );
  wrapper.findComponent(Checkbox).vm.$emit("update:modelValue", false);
  expect(wrapper.emitted("update:modelValue")?.[0]).toEqual([{ ...answers, [included.id]: false }]);
  await wrapper.setProps({ modelValue: { ...answers, [included.id]: false } });
  expect(wrapper.find(`#rewrite-${details.id}`).exists()).toBe(false);
  await wrapper.setProps({ modelValue: answers });
  expect(wrapper.find(`input#rewrite-${details.id}`).element).toHaveProperty(
    "value",
    "Saved test answer",
  );
});
it("shows conditional fields for design and exposes selection without mutating answers", () => {
  const { definition, details } = setup();
  wrapper = mount(Renderer, {
    props: { definition, modelValue: {}, design: true },
    global: { plugins: [PrimeVue] },
  });
  expect(wrapper.find(`#rewrite-${details.id}`).attributes("disabled")).toBeDefined();
  expect(wrapper.find(`[aria-label="Edit Details"]`).exists()).toBe(true);
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
});
it("shows validation messages only for visible required fields", async () => {
  const { definition, included } = setup();
  wrapper = mount(Renderer, {
    props: { definition, modelValue: { [included.id]: false }, validate: true },
    global: { plugins: [PrimeVue] },
  });
  expect(wrapper.find('[role="alert"]').exists()).toBe(false);
  await wrapper.setProps({ modelValue: { [included.id]: true } });
  expect(wrapper.find('[role="alert"]').text()).toBe("This field is required.");
});
it("renders frozen definitions without edit controls or mutation", () => {
  const { definition } = setup();
  wrapper = mount(Renderer, {
    props: { definition, modelValue: {}, design: true, readonly: true },
    global: { plugins: [PrimeVue] },
  });
  expect(wrapper.findAll("button")).toHaveLength(0);
  expect(wrapper.findAll("input")).toHaveLength(0);
  expect(wrapper.text()).toContain("Details");
  expect(wrapper.emitted()).toEqual({});
});
function tableSetup() {
  const definition = blankDraft().definition,
    section = newSection(),
    group = newGroup("table");
  group.tone = "blue";
  const table = group.table!;
  const form = newColumn("Form", "form", "select");
  form.options = [{ id: crypto.randomUUID(), label: "Broad", value: "broad" }];
  table.columns.push(form);
  const water = { ...newRow(), key: "water", label: "Water damage", required: true };
  const glass = { ...newRow(), key: "glass", label: "Glass", na_column_ids: [form.id] };
  table.rows.push(water, glass);
  section.groups.push(group);
  definition.sections.push(section);
  return { definition, group, table, form, water, glass };
}
it("renders coverage lines on one row with headers, N/A cells and tones", () => {
  const { definition, table } = tableSetup();
  table.included_position = "right";
  wrapper = mount(Renderer, {
    props: { definition, modelValue: {} },
    global: { plugins: [PrimeVue] },
  });
  expect(wrapper.find(".rewrite-group").classes()).toEqual(
    expect.arrayContaining(["rewrite-group--blue", "rewrite-group--toned"]),
  );
  expect(wrapper.findAll('[role="columnheader"]').map((cell) => cell.text())).toEqual([
    "Coverage",
    "Deductible",
    "Limit",
    "Form",
    "Included",
  ]);
  const rows = wrapper.findAll('[role="row"]');
  expect(rows).toHaveLength(3);
  expect(rows[1]!.find('[role="rowheader"]').text()).toBe("Water damage*");
  expect(rows[2]!.text()).toContain("Not applicable");
  expect(wrapper.find('[aria-label="Glass Form"]').exists()).toBe(false);
  expect(wrapper.find('[aria-label="Water damage Deductible"]').exists()).toBe(true);
});
it("disables declined rows and emits included and cell answers by stable keys", async () => {
  const { definition, table, water } = tableSetup();
  wrapper = mount(Renderer, {
    props: { definition, modelValue: {}, validate: true },
    global: { plugins: [PrimeVue] },
  });
  const deductible = () => wrapper.find('input[aria-label="Water damage Deductible"]');
  expect(deductible().attributes("disabled")).toBeDefined();
  expect(wrapper.find(".rewrite-table-row--declined").exists()).toBe(true);
  expect(wrapper.find('[role="alert"]').exists()).toBe(false);
  const toggle = wrapper
    .findAllComponents(Checkbox)
    .find((box) => box.props("ariaLabel") === "Water damage Included")!;
  toggle.vm.$emit("update:modelValue", true);
  expect(wrapper.emitted("update:modelValue")?.[0]).toEqual([{ [includedKey(water.id)]: true }]);
  await wrapper.setProps({ modelValue: { [includedKey(water.id)]: true } });
  expect(deductible().attributes("disabled")).toBeUndefined();
  expect(wrapper.findAll('[role="alert"]').map((alert) => alert.text())).toEqual([
    "Required.",
    "Required.",
    "Required.",
  ]);
  const limit = table.columns[1]!;
  wrapper
    .findAllComponents({ name: "InputNumber" })
    .find((input) => input.props("ariaLabel") === "Water damage Limit")!
    .vm.$emit("update:modelValue", 50000);
  expect(wrapper.emitted("update:modelValue")?.[1]).toEqual([
    { [includedKey(water.id)]: true, [cellKey(water.id, limit.id)]: 50000 },
  ]);
});
it.each(["left", "right"] as const)(
  "shows Included only on selected rows at the %s, independently of the old table setting",
  async (position) => {
    const { definition, table, water, glass } = tableSetup();
    table.included_column = false;
    table.included_position = position;
    water.included_checkbox = true;
    glass.included_checkbox = false;
    wrapper = mount(Renderer, {
      props: { definition, modelValue: { [includedKey(glass.id)]: false } },
      global: { plugins: [PrimeVue] },
    });
    expect(wrapper.findAllComponents(Checkbox)).toHaveLength(1);
    expect(wrapper.find('input[aria-label="Water damage Included"]').exists()).toBe(true);
    expect(wrapper.find('input[aria-label="Glass Included"]').exists()).toBe(false);
    expect(
      wrapper.find('input[aria-label="Water damage Deductible"]').attributes("disabled"),
    ).toBeDefined();
    expect(wrapper.find('input[aria-label="Glass Limit"]').attributes("disabled")).toBeUndefined();
    const glassName = wrapper.findAll(".rewrite-row-name").find((name) => name.text() === "Glass")!;
    expect(glassName.element.tagName).toBe("SPAN");
    await wrapper.setProps({ readonly: true });
    expect(wrapper.findAllComponents(Checkbox)).toHaveLength(position === "left" ? 1 : 0);
    const glassRow = wrapper.findAll('[role="row"]').find((row) => row.text().includes("Glass"))!;
    expect(glassRow.findAllComponents(Checkbox)).toHaveLength(0);
    if (position === "right") expect(glassRow.find(".rewrite-table-included").text()).toBe("");
  },
);
it("renders blank rows as selectable spacers in design and empty non-input gaps in forms", async () => {
  const { definition, table } = tableSetup();
  const spacer = newRow("spacer");
  table.rows.splice(1, 0, spacer);
  wrapper = mount(Renderer, {
    props: { definition, modelValue: {}, design: true },
    global: { plugins: [PrimeVue] },
  });
  await wrapper.find('[aria-label="Edit blank row"]').trigger("click");
  expect(wrapper.emitted("select")).toEqual([[spacer.id]]);
  expect(wrapper.find(".rewrite-table-row--spacer").findAll("input")).toHaveLength(0);
  await wrapper.setProps({ design: false });
  const gap = wrapper.find(".rewrite-table-row--spacer");
  expect(gap.attributes("aria-hidden")).toBe("true");
  expect(gap.text()).toBe("");
  expect(gap.findAll("input, button")).toHaveLength(0);
  expect(wrapper.findAll('[role="row"]')).toHaveLength(3);
  await wrapper.setProps({ readonly: true });
  expect(wrapper.find(".rewrite-table-row--spacer").text()).toBe("");
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
});
it("selects table rows and columns in design mode and freezes them when read-only", async () => {
  const { definition, form, glass } = tableSetup();
  wrapper = mount(Renderer, {
    props: { definition, modelValue: {}, design: true, selectedId: glass.id },
    global: { plugins: [PrimeVue] },
  });
  await wrapper.find('[aria-label="Edit row Glass"]').trigger("click");
  await wrapper.find('[aria-label="Edit column Form"]').trigger("click");
  expect(wrapper.emitted("select")).toEqual([[glass.id], [form.id]]);
  expect(wrapper.find('[aria-label="Edit row Glass"]').attributes("aria-pressed")).toBe("true");
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
  const rowChildRoles = wrapper
    .findAll('[role="row"]')
    .flatMap((row) => Array.from(row.element.children, (child) => child.getAttribute("role")));
  expect(new Set(rowChildRoles)).toEqual(new Set(["rowheader", "columnheader", "cell"]));
  await wrapper.setProps({ readonly: true });
  expect(wrapper.findAll("button")).toHaveLength(0);
  // New tables put Included on the left; read-only rows keep that box but cannot change it.
  const inputs = wrapper.findAll("input");
  expect(inputs).toHaveLength(2);
  expect(
    inputs.every(
      (input) =>
        input.attributes("type") === "checkbox" && input.attributes("readonly") !== undefined,
    ),
  ).toBe(true);
  expect(wrapper.text()).toContain("Water damage");
});
it("hides a table group when every row is conditionally hidden", async () => {
  const { definition, table } = tableSetup();
  const section = definition.sections[0]!;
  const controls = newGroup();
  const pool = { ...newField(), key: "pool", label: "Pool", type: "checkbox" as const };
  controls.fields.push(pool);
  section.groups.unshift(controls);
  for (const row of table.rows)
    row.show_when = { field_id: pool.id, operator: "equals" as const, value: true };
  table.rows.splice(1, 0, newRow("spacer"));
  wrapper = mount(Renderer, {
    props: { definition, modelValue: {} },
    global: { plugins: [PrimeVue] },
  });
  expect(wrapper.find('[role="table"]').exists()).toBe(false);
  await wrapper.setProps({ modelValue: { [pool.id]: true } });
  expect(wrapper.findAll('[role="table"] [role="rowheader"]')).toHaveLength(2);
});
function radioSetup(required = false) {
  const definition = blankDraft().definition,
    section = newSection(),
    group = newGroup();
  const construction = {
    ...newField(),
    type: "radio" as const,
    label: "Construction",
    key: "construction",
    required,
    options: [
      { id: crypto.randomUUID(), label: "Frame", value: "frame" },
      { id: crypto.randomUUID(), label: "Masonry", value: "masonry" },
    ],
  };
  group.fields.push(construction);
  section.groups.push(group);
  definition.sections.push(section);
  return { definition, construction };
}
it("renders radio fields as a labelled radiogroup that stores option values", async () => {
  const { definition, construction } = radioSetup(true);
  wrapper = mount(Renderer, {
    props: { definition, modelValue: {}, validate: true },
    global: { plugins: [PrimeVue] },
  });
  const group = wrapper.get('[role="radiogroup"]');
  const label = wrapper.get(`#${group.attributes("aria-labelledby")}`);
  expect(label.element.tagName).toBe("SPAN");
  expect(label.text()).toContain("Construction");
  expect(group.attributes()).toMatchObject({ "aria-required": "true", "aria-invalid": "true" });
  expect(group.attributes("aria-describedby")).toBe(`error-${construction.id}`);
  const inputs = group.findAll('input[type="radio"]');
  expect(inputs).toHaveLength(2);
  expect(new Set(inputs.map((input) => input.attributes("name"))).size).toBe(1);
  for (const input of inputs)
    expect(wrapper.get(`label[for="${input.attributes("id")}"]`).text()).toMatch(/Frame|Masonry/);
  await inputs[1]!.setValue(true);
  expect(wrapper.emitted("update:modelValue")?.at(-1)).toEqual([{ [construction.id]: "masonry" }]);
  expect(wrapper.find(".rewrite-radio--horizontal").exists()).toBe(true);
  expect(wrapper.find(".rewrite-radio-clear").exists()).toBe(false);
});
it("offers Clear only for answered optional radios and returns focus to the group", async () => {
  const { definition, construction } = radioSetup();
  construction.radio_layout = "vertical";
  wrapper = mount(Renderer, {
    props: { definition, modelValue: {} },
    global: { plugins: [PrimeVue] },
    attachTo: document.body,
  });
  expect(wrapper.find(".rewrite-radio--vertical").exists()).toBe(true);
  expect(wrapper.find(".rewrite-radio-clear").exists()).toBe(false);
  await wrapper.setProps({ modelValue: { [construction.id]: "frame" } });
  const clear = wrapper.get(".rewrite-radio-clear");
  expect(clear.attributes("aria-label")).toBe("Clear Construction");
  expect(clear.element.closest('[role="radiogroup"]')).toBeNull();
  await clear.trigger("click");
  expect(wrapper.emitted("update:modelValue")?.at(-1)).toEqual([{ [construction.id]: null }]);
  await wrapper.setProps({ modelValue: { [construction.id]: null } });
  await new Promise((resolve) => setTimeout(resolve));
  expect(wrapper.find(".rewrite-radio-clear").exists()).toBe(false);
  expect(document.activeElement?.id).toBe(
    wrapper.findAll('input[type="radio"]')[0]!.attributes("id"),
  );
  await wrapper.setProps({ modelValue: { [construction.id]: "frame" }, readonly: true });
  expect(wrapper.find(".rewrite-radio-clear").exists()).toBe(false);
});
it("disables radios in design mode and explains when no options exist", async () => {
  const { definition, construction } = radioSetup();
  wrapper = mount(Renderer, {
    props: { definition, modelValue: { [construction.id]: "frame" }, design: true },
    global: { plugins: [PrimeVue] },
  });
  expect(
    wrapper
      .findAll('input[type="radio"]')
      .every((input) => input.attributes("disabled") !== undefined),
  ).toBe(true);
  expect(wrapper.find(".rewrite-radio-clear").exists()).toBe(false);
  construction.options = [];
  await wrapper.setProps({ definition: structuredClone(definition) });
  expect(wrapper.find('[role="radiogroup"]').exists()).toBe(false);
  expect(wrapper.text()).toContain("No options yet.");
});
function sourceSetup() {
  const definition = blankDraft().definition,
    section = newSection(),
    group = newGroup();
  const picker = { ...newField(), type: "member" as const, label: "Insured", key: "insured" };
  const mailing = {
    ...newField(),
    type: "address" as const,
    label: "Mailing address",
    key: "mailing",
    required: true,
    source: {
      entity: "account" as const,
      attribute: "address",
      picker_field_id: null,
      address_type: null,
    },
  };
  const insuredName = {
    ...newField(),
    label: "Insured name",
    key: "insured_name",
    source: {
      entity: "member" as const,
      attribute: "name",
      picker_field_id: picker.id,
      address_type: null,
    },
  };
  const risk = {
    ...newField(),
    type: "address" as const,
    label: "Risk address",
    key: "risk",
    required: true,
    address_line2: false,
    default_province: "ON" as const,
  };
  group.fields.push(picker, mailing, insuredName, risk);
  section.groups.push(group);
  definition.sections.push(section);
  const member = (id: number, name: string): SourceContext["members"][number] => ({
    id,
    name,
    first_name: null,
    last_name: null,
    company_name: null,
    date_of_birth: null,
    relationship: null,
    member_type: "insured",
    is_primary: id === 7,
    phone: null,
    email: null,
    addresses: { primary: null, mailing: null, home: null, billing: null },
  });
  const context: SourceContext = {
    account: {
      customer_code: "123456",
      name: "Doe Household",
      phone: null,
      email: null,
      address: {
        address1: "1 Main St",
        address2: null,
        city: "Ottawa",
        province: "ON",
        postal_code: null,
      },
    },
    members: [member(7, "John Doe"), member(8, "Jane Doe")],
    primary_insured_id: 7,
  };
  return { definition, picker, mailing, insuredName, risk, context };
}
const selectFor = (inputId: string) =>
  wrapper.findAllComponents(Select).find((select) => select.props("inputId") === inputId)!;
it("renders editable addresses as labelled parts with a default province and postal formatting", async () => {
  const { definition, risk, context } = sourceSetup();
  wrapper = mount(Renderer, {
    props: { definition, modelValue: {}, context, validate: true },
    global: { plugins: [PrimeVue] },
  });
  const address = wrapper.findAll(".rewrite-address").find((item) =>
    wrapper
      .get(`#${item.attributes("aria-labelledby")}`)
      .text()
      .includes("Risk address"),
  )!;
  expect(address.attributes("role")).toBe("group");
  const label = wrapper.get(`#${address.attributes("aria-labelledby")}`);
  expect(label.element.tagName).toBe("SPAN");
  expect(label.text()).toContain("Risk address");
  const inputs = address.findAll("input");
  expect(
    inputs.map((input) => wrapper.get(`label[for="${input.attributes("id")}"]`).text()),
  ).toEqual(["Street address*", "City*", "Postal code*"]);
  expect(address.get(".rewrite-address-part--province .p-select-label").text()).toBe("ON");
  const street = inputs[0]!;
  const streetError = wrapper.get(`#${street.attributes("aria-describedby")}`);
  expect(streetError.text()).toBe("Enter the street address.");
  expect(street.attributes("aria-required")).toBe("true");
  await street.setValue("9 Side Rd");
  // The default province is shown, never written into the raw answers.
  expect(wrapper.emitted("update:modelValue")?.at(-1)).toEqual([
    { [addressKey(risk.id, "address1")]: "9 Side Rd" },
  ]);
  const postalKey = addressKey(risk.id, "postal_code");
  await wrapper.setProps({ modelValue: { [postalKey]: "k7l3n6" } });
  await inputs[2]!.trigger("blur");
  expect(wrapper.emitted("update:modelValue")?.at(-1)).toEqual([{ [postalKey]: "K7L 3N6" }]);
  selectFor(street.attributes("id")!.replace(/address1$/, "province")).vm.$emit(
    "update:modelValue",
    "QC",
  );
  expect(wrapper.emitted("update:modelValue")?.at(-1)).toEqual([
    { [postalKey]: "k7l3n6", [addressKey(risk.id, "province")]: "QC" },
  ]);
});
it("shows locked account and member values with their source and follows the member picker", async () => {
  const { definition, picker, insuredName, context } = sourceSetup();
  wrapper = mount(Renderer, {
    props: { definition, modelValue: {}, context },
    global: { plugins: [PrimeVue] },
  });
  const address = wrapper.findAll(".rewrite-address")[0]!;
  const parts = address.findAll("input");
  expect(parts).toHaveLength(5);
  expect(parts.map((part) => (part.element as HTMLInputElement).value)).toEqual([
    "1 Main St",
    "",
    "Ottawa",
    "ON",
    "",
  ]);
  for (const part of parts) {
    expect(part.attributes("readonly")).toBeDefined();
    expect(part.attributes("disabled")).toBeUndefined();
  }
  expect(address.findAll(".pi-lock")).toHaveLength(5);
  expect(wrapper.text()).toContain("From account · Address");
  const name = wrapper.get(`input#rewrite-${insuredName.id}`);
  expect(name.element).toHaveProperty("value", "John Doe");
  expect(name.attributes("readonly")).toBeDefined();
  expect(wrapper.text()).toContain("From Insured · Full or company name");
  await parts[0]!.setValue("Must not override");
  await parts[0]!.trigger("blur");
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
  const select = selectFor(`rewrite-${picker.id}`);
  expect(select.props()).toMatchObject({ modelValue: 7, disabled: false, showClear: true });
  expect((select.props("options") as unknown[]).length).toBe(2);
  select.vm.$emit("update:modelValue", 8);
  expect(wrapper.emitted("update:modelValue")?.at(-1)).toEqual([{ [picker.id]: 8 }]);
  await wrapper.setProps({ modelValue: { [picker.id]: 8 } });
  expect(wrapper.get(`input#rewrite-${insuredName.id}`).element).toHaveProperty(
    "value",
    "Jane Doe",
  );
  select.vm.$emit("update:modelValue", undefined);
  expect(wrapper.emitted("update:modelValue")?.at(-1)).toEqual([{ [picker.id]: null }]);
});
it("disables member pickers until an account is loaded and explains missing locked values", async () => {
  const { definition, picker, mailing, context } = sourceSetup();
  wrapper = mount(Renderer, {
    props: { definition, modelValue: {}, validate: true },
    global: { plugins: [PrimeVue] },
  });
  expect(selectFor(`rewrite-${picker.id}`).props()).toMatchObject({
    disabled: true,
    placeholder: "Load an account first",
  });
  const street = wrapper.findAll(".rewrite-address")[0]!.findAll("input")[0]!;
  expect(street.element).toHaveProperty("value", "");
  expect(street.attributes("placeholder")).toBe("Load an account");
  expect(wrapper.get(`#error-${mailing.id}`).text()).toBe("Load an account to fill this field.");
  context.account.address = {
    address1: null,
    address2: null,
    city: null,
    province: null,
    postal_code: null,
  };
  await wrapper.setProps({ context });
  expect(street.attributes("placeholder")).toBe("Not on file");
  expect(wrapper.get(`#error-${mailing.id}`).text()).toBe(
    "The account has no address on file. Update the account.",
  );
});
it("keeps sourced dates in read-only controls and respects frozen values in issued views", async () => {
  const { definition, insuredName, context } = sourceSetup();
  insuredName.type = "date";
  insuredName.source.attribute = "date_of_birth";
  context.members[0]!.date_of_birth = "1980-04-15";
  wrapper = mount(Renderer, {
    props: { definition, modelValue: {}, context },
    global: { plugins: [PrimeVue] },
  });
  const date = wrapper.get(`input#rewrite-${insuredName.id}`);
  expect(date.attributes("type")).toBe("date");
  expect(date.attributes("readonly")).toBeDefined();
  expect(date.attributes("disabled")).toBeUndefined();
  expect(date.element).toHaveProperty("value", "1980-04-15");
  await wrapper.setProps({ lockedAnswers: { [insuredName.id]: "1979-01-02" } });
  expect(date.element).toHaveProperty("value", "1979-01-02");
  await wrapper.setProps({ readonly: true });
  expect(wrapper.find(`input#rewrite-${insuredName.id}`).exists()).toBe(false);
  expect(wrapper.findAll(".rewrite-locked-value").at(-1)!.text()).toBe("1979-01-02");
});
it("shows formatted addresses and member names when read-only", () => {
  const { definition, picker, risk, context } = sourceSetup();
  wrapper = mount(Renderer, {
    props: {
      definition,
      modelValue: {
        [picker.id]: 8,
        [addressKey(risk.id, "address1")]: "9 Side Rd",
        [addressKey(risk.id, "city")]: "Kingston",
        [addressKey(risk.id, "postal_code")]: "K7L 3N6",
      },
      context,
      readonly: true,
    },
    global: { plugins: [PrimeVue] },
  });
  const values = wrapper.findAll(".rewrite-readonly").map((value) => value.element.textContent);
  expect(values).toEqual(["Jane Doe", "9 Side Rd\nKingston, ON K7L 3N6"]);
  expect(wrapper.find("input").exists()).toBe(false);
});

const option = (value: string, label = value) => ({ id: crypto.randomUUID(), label, value });
function single(fields: CoverageField[], patch: Partial<CoverageGroup> = {}) {
  const definition = blankDraft().definition,
    section = newSection(),
    group = { ...newGroup(), ...patch };
  group.fields.push(...fields);
  section.groups.push(group);
  definition.sections.push(section);
  return { definition, group };
}
/** Mounts like a parent with v-model, so emitted answers flow straight back in. */
function mountModel(definition: CoverageDefinition, answers: Answers = {}, extra = {}) {
  wrapper = mount(Renderer, {
    attachTo: document.body,
    props: {
      definition,
      modelValue: answers,
      ...extra,
      "onUpdate:modelValue": (value: Answers) => wrapper.setProps({ modelValue: value }),
    },
    global: { plugins: [PrimeVue] },
  });
  return wrapper;
}
const answersNow = () => (wrapper.props() as { modelValue: Answers }).modelValue;
it("omits grouping for plain numbers by default and supports it across every number input", () => {
  const year: CoverageField = {
    ...newField(),
    key: "year",
    label: "Year",
    type: "number",
    unit: "",
  };
  const grouped: CoverageField = {
    ...newField(),
    key: "area",
    label: "Area",
    type: "number",
    use_grouping: true,
  };
  const premium: CoverageField = {
    ...newField(),
    key: "premium",
    label: "Premium",
    type: "currency",
  };
  const { definition } = single([year, grouped, premium]);
  const tableGroup = newGroup("table");
  const table = tableGroup.table!;
  table.columns = [
    newColumn("Amount", "amount", "number"),
    newColumn("Premium", "table_premium", "currency"),
  ];
  const row = newRow();
  row.key = "line";
  row.label = "Line";
  row.inputs.push({
    ...newRowInput(),
    key: "extra_amount",
    label: "Extra amount",
    use_grouping: true,
  });
  table.rows.push(row);
  definition.sections[0]!.groups.push(tableGroup);

  mountModel(definition, { [year.id]: 2019, [grouped.id]: 12345 });

  expect(wrapper.findAllComponents(InputNumber).map((input) => input.props("useGrouping"))).toEqual(
    [false, true, true, true, false, true],
  );
  expect(wrapper.get(`#rewrite-${year.id}`).element).toHaveProperty("value", "2019");
  expect(wrapper.get(`#rewrite-${grouped.id}`).element).toHaveProperty("value", "12,345");
});
it("stores checkbox group answers in option order and shows them read-only", async () => {
  const features: CoverageField = {
    ...newField(),
    key: "features",
    label: "Protection",
    type: "checkbox_group",
    options: [option("alarm", "Alarm"), option("sprinkler", "Sprinklers")],
  };
  const { definition } = single([features]);
  mountModel(definition);
  const group = wrapper.get('[role="group"]');
  expect(group.attributes("aria-labelledby")).toBe(
    wrapper.get(".rewrite-field-label").attributes("id"),
  );
  const [alarm, sprinkler] = wrapper.findAllComponents(Checkbox);
  sprinkler!.vm.$emit("update:modelValue", true);
  await nextTick();
  alarm!.vm.$emit("update:modelValue", true);
  await nextTick();
  expect(answersNow()[features.id]).toEqual(["alarm", "sprinkler"]);
  sprinkler!.vm.$emit("update:modelValue", false);
  await nextTick();
  expect(answersNow()[features.id]).toEqual(["alarm"]);
  await wrapper.setProps({ readonly: true, modelValue: { [features.id]: ["sprinkler", "alarm"] } });
  expect(wrapper.get(".rewrite-readonly").text()).toBe("Alarm, Sprinklers");
});
it("renders label-only content without controls in design, editable and issued views", async () => {
  const label: CoverageField = {
    ...newField(),
    type: "label",
    label: "Building details <script>plain text</script>",
    cell_span: 2,
  };
  const { definition } = single([label], { field_columns: 2 });
  wrapper = mount(Renderer, {
    props: { definition, modelValue: {}, design: true },
    global: { plugins: [PrimeVue] },
  });
  expect(wrapper.get(".rewrite-static-label").text()).toBe(label.label);
  expect(wrapper.find("input, textarea, select, script").exists()).toBe(false);
  await wrapper.get(`[aria-label="Edit ${label.label}"]`).trigger("click");
  expect(wrapper.emitted("select")).toEqual([[label.id]]);
  await wrapper.setProps({ design: false });
  expect(wrapper.get(".rewrite-static-label").text()).toBe(label.label);
  expect(wrapper.find("input, textarea, select, button, label").exists()).toBe(false);
  await wrapper.setProps({ readonly: true });
  expect(wrapper.get(".rewrite-static-label").text()).toBe(label.label);
  expect(wrapper.find("input, textarea, select, button, label").exists()).toBe(false);
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
});
it("renders blank rows, hidden labels and number units", async () => {
  const spacer: CoverageField = { ...newField(), type: "spacer" };
  const hidden: CoverageField = {
    ...newField(),
    key: "notes",
    label: "Notes",
    label_display: "hidden",
  };
  const wide: CoverageField = {
    ...newField(),
    key: "remarks",
    label: "Remarks",
    type: "textarea",
    label_display: "hidden_full_width",
  };
  const area: CoverageField = {
    ...newField(),
    key: "area",
    label: "Area",
    type: "number",
    unit: "sq ft",
  };
  const { definition } = single([spacer, hidden, wide, area]);
  wrapper = mount(Renderer, {
    props: { definition, modelValue: { [area.id]: 240 } },
    global: { plugins: [PrimeVue] },
  });
  const rows = wrapper.findAll(".rewrite-field");
  expect(rows[0]!.find(".rewrite-spacer").exists()).toBe(true);
  expect(rows[0]!.find("input, label").exists()).toBe(false);
  // Hidden labels stay available to screen readers and keep the control labelled.
  const notesLabel = wrapper.get(`label[for="rewrite-${hidden.id}"]`);
  expect(notesLabel.get("span").classes()).toContain("sr-only");
  expect(notesLabel.text()).toBe("Notes");
  expect(rows[2]!.get(".rewrite-field-row").classes()).toContain("rewrite-field-row--full");
  expect(wrapper.get(`label[for="rewrite-${wide.id}"]`).classes()).toContain("sr-only");
  expect(rows[3]!.get(".rewrite-unit").text()).toBe("sq ft");
  expect(wrapper.get(`label[for="rewrite-${area.id}"]`).text()).toBe("Area, in sq ft");
  await wrapper.setProps({ readonly: true });
  expect(wrapper.findAll(".rewrite-readonly").at(-1)!.text()).toBe("240 sq ft");
  await wrapper.setProps({ readonly: false, design: true });
  expect(wrapper.find('[aria-label="Edit blank row"]').exists()).toBe(true);
  expect(wrapper.get(".rewrite-spacer-caption").text()).toBe("Blank row");
});
it("keeps a hidden field's cell in place without shifting its neighbours", async () => {
  const show: CoverageField = { ...newField(), key: "show", label: "Show", type: "checkbox" };
  const right: CoverageField = {
    ...newField(),
    key: "right",
    label: "Right",
    column: 2,
    show_when: { field_id: show.id, operator: "equals", value: true },
  };
  const { definition } = single([show, right], { field_columns: 2 });
  wrapper = mount(Renderer, {
    props: { definition, modelValue: { [show.id]: true } },
    global: { plugins: [PrimeVue] },
  });
  const columns = wrapper.findAll(".rewrite-field-cell");
  expect(columns.map((column) => column.find("label, span").text())).toEqual(["Show", "Right"]);
  await wrapper.setProps({ modelValue: { [show.id]: false } });
  expect(wrapper.findAll(".rewrite-field-cell")).toHaveLength(2);
  expect(wrapper.findAll(".rewrite-field-cell")[1]!.classes()).toContain(
    "rewrite-field-cell--blank",
  );
  expect(wrapper.find(`#rewrite-${right.id}`).exists()).toBe(false);
  await wrapper.setProps({ design: true });
  expect(wrapper.findAll(".rewrite-field-cell")).toHaveLength(2);
});
it("drops entirely hidden lines and keeps the following line's order and width", async () => {
  const show: CoverageField = { ...newField(), key: "show", label: "Show", type: "checkbox" };
  const conditional: CoverageField = {
    ...newField(),
    key: "conditional",
    label: "Conditional",
    new_line: true,
    cell_span: "full",
    show_when: { field_id: show.id, operator: "equals", value: true },
  };
  const last = { ...newField(), key: "last", label: "Last", new_line: true };
  const { definition } = single([show, conditional, last], {
    field_columns: 4,
    label_placement: "above",
  });
  wrapper = mount(Renderer, {
    props: { definition, modelValue: { [show.id]: true } },
    global: { plugins: [PrimeVue] },
  });
  expect(wrapper.findAll(".rewrite-field-line")).toHaveLength(3);
  const lastCellStyle = wrapper.findAll(".rewrite-field-cell").at(-1)!.attributes("style");
  await wrapper.setProps({ modelValue: { [show.id]: false } });
  expect(wrapper.findAll(".rewrite-field-line")).toHaveLength(2);
  expect(wrapper.findAll(".rewrite-field-cell").at(-1)!.attributes("style")).toBe(lastCellStyle);
  expect(wrapper.findAll("input").at(-1)!.attributes("id")).toBe(`rewrite-${last.id}`);
});
it("keeps blank rows only while two field columns can sit side by side", async () => {
  const show: CoverageField = { ...newField(), key: "show", label: "Show", type: "checkbox" };
  const spacer: CoverageField = { ...newField(), type: "spacer" };
  const right: CoverageField = {
    ...newField(),
    key: "right",
    label: "Right",
    column: 2,
    show_when: { field_id: show.id, operator: "equals", value: true },
  };
  const lonely: CoverageField = { ...spacer, id: crypto.randomUUID(), column: 2 };
  const { definition } = single([show, spacer, right, lonely], {
    field_columns: 2,
    field_layout: "columns",
  });
  wrapper = mount(Renderer, {
    props: { definition, modelValue: { [show.id]: true } },
    global: { plugins: [PrimeVue] },
  });
  // Side by side the blank row stays in the DOM; CSS drops it once the columns stack.
  expect(wrapper.findAll(".rewrite-field-line")).toHaveLength(2);
  expect(wrapper.findAll(".rewrite-field--spacer")).toHaveLength(2);
  await wrapper.setProps({ modelValue: { [show.id]: false } });
  // The entirely blank line is retained for wide layouts; CSS drops it when stacked.
  expect(wrapper.findAll(".rewrite-field-line")).toHaveLength(2);
  expect(wrapper.findAll(".rewrite-field-line")[1]!.classes()).toContain(
    "rewrite-field-line--empty",
  );
  expect(wrapper.findAll(".rewrite-field--spacer")).toHaveLength(2);
  expect(wrapper.findAll(".rewrite-field")).toHaveLength(3);
  await wrapper.setProps({ design: true });
  expect(wrapper.findAll(".rewrite-field-line")).toHaveLength(2);
  expect(wrapper.findAll(".rewrite-field--spacer")).toHaveLength(2);
});
it("gives a spanning group its own full-width band between two-column bands", () => {
  const definition = blankDraft().definition,
    section = { ...newSection(), columns: 2 as const };
  const titled = (title: string, patch: Partial<CoverageGroup> = {}) => ({
    ...newGroup(),
    title,
    ...patch,
  });
  section.groups.push(
    titled("Insured"),
    titled("Location", { column: 2 }),
    titled("Coverages", { span: true }),
    titled("Discounts", { column: 2 }),
  );
  definition.sections.push(section);
  wrapper = mount(Renderer, {
    props: { definition, modelValue: {}, design: true },
    global: { plugins: [PrimeVue] },
  });
  const bands = wrapper.get(".rewrite-bands").element.children;
  const titles = (el: Element) =>
    [...el.querySelectorAll(".rewrite-group-title")].map((title) => title.textContent?.trim());
  expect(bands).toHaveLength(3);
  expect([...bands[0]!.children].map(titles)).toEqual([["Insured"], ["Location"]]);
  expect(bands[1]!.classList.contains("rewrite-group")).toBe(true);
  expect(titles(bands[1]!)).toEqual(["Coverages"]);
  expect([...bands[2]!.children].map(titles)).toEqual([[], ["Discounts"]]);
});
it("puts the included checkbox before the coverage and adds row inputs", async () => {
  const definition = blankDraft().definition,
    section = newSection(),
    group = newGroup("table");
  const table = group.table!;
  table.included_position = "left";
  const row = { ...newRow(), key: "outbuilding", label: "Outbuilding" };
  const area = {
    ...newRowInput(),
    key: "sq_ft",
    label: "Area",
    type: "number" as const,
    unit: "sq ft",
  };
  const name = { ...newRowInput(), key: "name", label: "Name" };
  row.inputs.push(area, name);
  table.rows.push(row);
  section.groups.push(group);
  definition.sections.push(section);
  mountModel(definition);
  const header = wrapper.get('[role="rowheader"]:not(.rewrite-table-heading)');
  // Left checkboxes live in the coverage cell, so no separate included column is drawn.
  expect(wrapper.findAll('[role="columnheader"]')).toHaveLength(1 + table.columns.length);
  const included = header.get(`#${CSS.escape(wrapper.findComponent(Checkbox).props("inputId")!)}`);
  expect(header.get("label.rewrite-row-name").attributes("for")).toBe(included.attributes("id"));
  const areaInput = wrapper.findComponent(InputNumber);
  expect(areaInput.props("ariaLabel")).toBe("Outbuilding Area, in sq ft");
  expect(areaInput.props("disabled")).toBe(true);
  expect(header.get(`label[for="rewrite-${name.id}"]`).text()).toBe("Name");
  wrapper.findComponent(Checkbox).vm.$emit("update:modelValue", true);
  await nextTick();
  expect(wrapper.findComponent(InputNumber).props("disabled")).toBe(false);
  wrapper.findComponent(InputNumber).vm.$emit("update:modelValue", 240);
  await nextTick();
  expect(answersNow()).toEqual({ [includedKey(row.id)]: true, [area.id]: 240 });
  await wrapper.setProps({ readonly: true });
  expect(header.text()).toContain("240 sq ft");
});
function vehicles(patch: Partial<NonNullable<CoverageGroup["repeat"]>> = {}) {
  const leased: CoverageField = { ...newField(), key: "leased", label: "Leased", type: "checkbox" };
  const make: CoverageField = { ...newField(), key: "make", label: "Make" };
  const lessor: CoverageField = {
    ...newField(),
    key: "lessor",
    label: "Lessor",
    show_when: { field_id: leased.id, operator: "equals", value: true },
  };
  const { definition, group } = single([make, leased, lessor], { ...newGroup("repeat") });
  group.title = "Vehicles";
  group.repeat = {
    ...group.repeat!,
    key: "vehicles",
    item_label: "Vehicle",
    min_items: 1,
    max_items: 2,
    title_field_ids: [make.id],
    ...patch,
  };
  return { definition, group, make, leased, lessor };
}
it("adds and removes repeating items and moves focus to the new item", async () => {
  const { definition, group, make } = vehicles();
  mountModel(definition);
  const first = `${group.id}-item-1`;
  expect(wrapper.findAll(".rewrite-repeat-title").map((title) => title.text())).toEqual([
    "Vehicle 1",
  ]);
  const remove = () => wrapper.findAll('button[aria-label^="Remove"]');
  expect(remove()[0]!.attributes("disabled")).toBeDefined();
  await wrapper.get('[aria-label="Add vehicle"]').trigger("click");
  await nextTick();
  const [, second] = answersNow()[itemsKey(group.id)] as string[];
  expect(answersNow()[itemsKey(group.id)]).toEqual([first, second]);
  expect(document.activeElement?.id).toBe(`rewrite-${itemFieldId(second!, make.id)}`);
  expect(wrapper.get('[aria-label="Add vehicle"]').attributes("disabled")).toBeDefined();
  expect(wrapper.get(".rewrite-repeat-limit").text()).toBe("Up to 2 vehicles.");
  await wrapper.setProps({
    modelValue: { ...answersNow(), [itemFieldId(first, make.id)]: "Honda" },
  });
  expect(wrapper.findAll(".rewrite-repeat-title")[0]!.text()).toBe("Vehicle 1 · Honda");
  await wrapper.get('[aria-label="Remove Vehicle 1 · Honda"]').trigger("click");
  await nextTick();
  expect(answersNow()).toEqual({ [itemsKey(group.id)]: [second] });
  expect(document.activeElement?.textContent).toContain("Add vehicle");
});
it("lists line items as table rows and keeps hidden cells aligned", async () => {
  const { definition, group, leased, lessor } = vehicles({ layout: "line", max_items: 3 });
  const first = `${group.id}-item-1`;
  mountModel(definition, {
    [itemsKey(group.id)]: [first],
    [itemFieldId(first, leased.id)]: true,
    [itemFieldId(first, lessor.id)]: "Bank",
  });
  const table = wrapper.get('[role="table"]');
  expect(table.attributes("aria-label")).toBe("Vehicles");
  expect(table.findAll('[role="columnheader"]').map((head) => head.text())).toEqual([
    "Vehicle",
    "Make",
    "Leased",
    "Lessor",
    "Remove",
  ]);
  const row = () => wrapper.findAll('.rewrite-repeat-line[role="row"]')[1]!;
  expect(row().get('[role="rowheader"]').text()).toBe("Vehicle 1");
  expect(row().findAll('[role="cell"]')).toHaveLength(4);
  expect(
    row()
      .find(`[id="rewrite-${itemFieldId(first, lessor.id)}"]`)
      .exists(),
  ).toBe(true);
  row().findComponent(Checkbox).vm.$emit("update:modelValue", false);
  await nextTick();
  expect(row().findAll('[role="cell"]')).toHaveLength(4);
  expect(
    row()
      .find(`[id="rewrite-${itemFieldId(first, lessor.id)}"]`)
      .exists(),
  ).toBe(false);
});
it("shows repeating items read-only and a sample item in design mode", async () => {
  const { definition, make } = vehicles({ min_items: 0 });
  wrapper = mount(Renderer, {
    props: { definition, modelValue: {}, readonly: true },
    global: { plugins: [PrimeVue] },
  });
  expect(wrapper.get(".rewrite-repeat-empty").text()).toBe("No vehicles listed.");
  expect(wrapper.find('[aria-label="Add vehicle"]').exists()).toBe(false);
  await wrapper.setProps({ readonly: false, design: true });
  expect(wrapper.get(".rewrite-repeat-title").text()).toBe("Vehicle 1");
  expect(wrapper.find('[aria-label="Edit Make"]').exists()).toBe(true);
  expect(wrapper.get('[aria-label="Add vehicle"]').attributes("disabled")).toBeDefined();
  expect(wrapper.find(`#rewrite-${make.id}`).attributes("disabled")).toBeDefined();
  expect(wrapper.emitted("update:modelValue")).toBeUndefined();
});
