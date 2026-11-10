import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { mount, flushPromises, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Select from "primevue/select";
import Button from "primevue/button";
import Dialog from "primevue/dialog";
import ComponentEditorPage from "./ComponentEditorPage.vue";
import StepBuilderStepPage from "./StepBuilderStepPage.vue";
import DynamicForm from "@/components/wizard/DynamicForm.vue";
import CompactLayoutSettings from "@/components/wizard/CompactLayoutSettings.vue";
import type { FormComponent } from "@/services/commercialWizardApi";

const mocks = vi.hoisted(() => ({
  route: { params: { componentId: "7", stepId: "1" } },
  get: vi.fn(),
  list: vi.fn(),
  steps: vi.fn(),
  children: vi.fn(),
  update: vi.fn(),
  create: vi.fn(),
  toast: vi.fn(),
  push: vi.fn(),
  replace: vi.fn(),
}));
vi.mock("vue-router", () => ({
  useRoute: () => mocks.route,
  useRouter: () => ({ push: mocks.push, replace: mocks.replace }),
}));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toast }) }));
vi.mock("@/services/commercialWizardApi", () => ({
  commercialWizardApi: {
    getComponents: mocks.list,
    getSectionLibraryItem: mocks.get,
    getSections: mocks.steps,
    getSectionComponents: mocks.children,
    updateComponent: mocks.update,
    createComponent: mocks.create,
  },
}));
let wrapper: VueWrapper;
let component: FormComponent;
beforeEach(() => {
  vi.resetAllMocks();
  let now = Date.now();
  vi.spyOn(Date, "now").mockImplementation(() => ++now);
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  mocks.route.params.componentId = "7";
  component = {
    id: 7,
    name: "Coverage limits",
    code: "limits",
    section_type: "form",
    is_active: true,
    field_schema: {
      version: "1.0",
      fields: [{ key: "limit", name: "limit", label: "Limit", type: "currency" }],
    },
  };
  mocks.get.mockImplementation(async () => ({ data: structuredClone(component) }));
  mocks.list.mockImplementation(async () => ({
    data: { categories: [], components: [structuredClone(component)] },
  }));
  mocks.steps.mockResolvedValue({
    data: { steps: [{ id: 1, name: "Coverage", code: "coverage", order_priority: 1 }] },
  });
  mocks.children.mockImplementation(async () => ({
    data: { components: [structuredClone(component)] },
  }));
  mocks.update.mockImplementation(async (_id: number, payload: Partial<FormComponent>) => {
    component = { ...component, ...JSON.parse(JSON.stringify(payload)) };
    return { data: component };
  });
});
afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});
const global = {
  plugins: [PrimeVue],
  directives: { tooltip: () => {} },
  stubs: {
    VueDraggable: { template: "<div><slot /></div>" },
    teleport: true,
    DynamicStep: true,
    Vueform: true,
  },
};
async function openEditor() {
  wrapper = mount(ComponentEditorPage, { global });
  await flushPromises();
}
async function selectLayout(inputId: string, value: string) {
  const select = wrapper
    .findAllComponents(Select)
    .find((item) => item.props("inputId") === inputId)!;
  expect(select.exists()).toBe(true);
  select.vm.$emit("update:modelValue", value);
  await flushPromises();
}
async function click(label: string) {
  await wrapper
    .findAllComponents(Button)
    .find((item) => item.props("label") === label)!
    .trigger("click");
  await flushPromises();
}
it("defaults existing components to Standard and previews, saves and reloads Compact", async () => {
  await openEditor();
  expect(wrapper.find(".compact-form").exists()).toBe(false);
  await selectLayout("component-layout", "compact");
  expect(wrapper.findComponent(DynamicForm).props()).toMatchObject({
    schema: { layout: "compact" },
  });
  expect(wrapper.find(".compact-form").exists()).toBe(true);
  await click("Save");
  expect(mocks.update).toHaveBeenCalledWith(
    7,
    expect.objectContaining({ field_schema: expect.objectContaining({ layout: "compact" }) }),
  );
  wrapper.unmount();
  await openEditor();
  expect(wrapper.findComponent(DynamicForm).props()).toMatchObject({
    schema: { layout: "compact" },
  });
  await selectLayout("component-layout", "standard");
  await click("Save");
  expect(component.field_schema.layout).toBe("standard");
  expect(wrapper.find(".compact-form").exists()).toBe(false);
  expect(component.field_schema.fields?.[0]?.key).toBe("limit");
});
it("switches Desktop and Mobile preview without saving device settings or resetting values", async () => {
  await openEditor();
  const canvas = () => wrapper.find(".component-preview-canvas");
  const form = () => wrapper.findComponent(DynamicForm);
  expect(canvas().attributes("style")).toContain("width: 1100px");
  expect(form().props()).toMatchObject({ previewDevice: "desktop" });
  form().vm.$emit("update:modelValue", { limit: 500 });
  await flushPromises();
  await click("Mobile");
  expect(canvas().attributes("style")).toContain("width: 390px");
  expect(form().props()).toMatchObject({ previewDevice: "mobile", modelValue: { limit: 500 } });
  expect(wrapper.find('button[aria-pressed="true"]').text()).toBe("Mobile");
  await click("Hide Preview");
  await click("Show Preview");
  expect(form().props()).toMatchObject({ previewDevice: "mobile", modelValue: { limit: 500 } });
  await click("Desktop");
  expect(canvas().attributes("style")).toContain("width: 1100px");
  await click("Save");
  expect(component.field_schema).not.toHaveProperty("previewDevice");
  expect(mocks.update).toHaveBeenCalledTimes(1);
});
it("previews and persists column count and group placement through both editors", async () => {
  component.field_schema = {
    ...component.field_schema,
    layout: "compact",
    groups: [{ key: "limits", label: "Limits" }],
    fields: [{ key: "limit", name: "limit", label: "Limit", type: "currency", group: "limits" }],
  };
  await openEditor();
  const settings = wrapper.findComponent(CompactLayoutSettings);
  const selects = settings.findAllComponents(Select);
  selects[0]!.vm.$emit("update:modelValue", "two");
  await flushPromises();
  settings.findAllComponents(Select)[1]!.vm.$emit("update:modelValue", "right");
  await flushPromises();
  expect(wrapper.find(".compact-form-lane--right").text()).toContain("Limits");
  await click("Save");
  expect(component.field_schema).toMatchObject({
    compactColumns: "two",
    groups: [{ key: "limits", placement: "right" }],
  });
  wrapper.unmount();
  await openEditor();
  expect(wrapper.findComponent(CompactLayoutSettings).props()).toMatchObject({
    columns: "two",
    groups: [{ placement: "right" }],
  });
  wrapper.unmount();
  wrapper = mount(StepBuilderStepPage, { global });
  await flushPromises();
  await wrapper
    .findAllComponents(Button)
    .find((button) => button.props("icon") === "pi pi-pencil" && !button.props("label"))!
    .trigger("click");
  await flushPromises();
  const stepSettings = wrapper.findComponent(CompactLayoutSettings);
  expect(stepSettings.props()).toMatchObject({ columns: "two", groups: [{ placement: "right" }] });
  stepSettings.findAllComponents(Select)[1]!.vm.$emit("update:modelValue", "full");
  await flushPromises();
  stepSettings.findAllComponents(Select)[0]!.vm.$emit("update:modelValue", "one");
  await flushPromises();
  expect(stepSettings.findAllComponents(Select)[1]!.props("disabled")).toBe(true);
  await click("Save Changes");
  expect(component.field_schema).toMatchObject({
    compactColumns: "one",
    groups: [{ placement: "full" }],
  });
  expect(component.field_schema.fields?.[0]?.key).toBe("limit");
});
it("reorders groups beside column selectors and persists their order in both editors", async () => {
  component.field_schema = {
    layout: "compact",
    compactColumns: "two",
    groups: [
      { key: "a", label: "A", placement: "left" },
      { key: "b", label: "B", placement: "left" },
    ],
    fields: ["a", "b"].map((key) => ({ key, name: key, label: key, type: "text", group: key })),
  };
  await openEditor();
  const settings = wrapper.findComponent(CompactLayoutSettings);
  expect(settings.findAllComponents(Select)[1]!.props("options")).toContainEqual({
    label: "Column 1",
    value: "left",
  });
  expect(settings.find('[aria-label="Move A up"]').attributes("disabled")).toBeDefined();
  await settings.find('[aria-label="Move B up"]').trigger("click");
  await flushPromises();
  expect(
    wrapper
      .find(".compact-form-lane--left")
      .findAll("h4")
      .map((el) => el.text()),
  ).toEqual(["B", "A"]);
  await click("Save");
  expect(component.field_schema.groups?.map((group) => [group.key, group.order])).toEqual([
    ["b", 0],
    ["a", 1],
  ]);
  wrapper.unmount();
  wrapper = mount(StepBuilderStepPage, { global });
  await flushPromises();
  await wrapper
    .findAllComponents(Button)
    .find((button) => button.props("icon") === "pi pi-pencil" && !button.props("label"))!
    .trigger("click");
  await flushPromises();
  const step = wrapper.findComponent(CompactLayoutSettings);
  expect(step.find('[aria-label="Move A down"]').attributes("disabled")).toBeDefined();
  await step.find('[aria-label="Move B down"]').trigger("click");
  await flushPromises();
  await click("Save Changes");
  expect(component.field_schema.groups?.map((group) => [group.key, group.order])).toEqual([
    ["a", 0],
    ["b", 1],
  ]);
  expect(component.field_schema.fields?.map((field) => field.key)).toEqual(["a", "b"]);
});
it("previews and persists checkbox label position in both component editors", async () => {
  component.field_schema = {
    layout: "compact",
    fields: [{ key: "included", name: "included", label: "Included", type: "checkbox" }],
  };
  await openEditor();
  await selectLayout("checkbox-label-0", "right");
  expect(wrapper.find(".checkbox-label--right").exists()).toBe(true);
  await click("Save");
  expect(component.field_schema.fields?.[0]?.checkboxLabelPosition).toBe("right");
  wrapper.unmount();
  await openEditor();
  expect(wrapper.find(".checkbox-label--right").exists()).toBe(true);
  wrapper.unmount();
  wrapper = mount(StepBuilderStepPage, { global });
  await flushPromises();
  await wrapper
    .findAllComponents(Button)
    .find((button) => button.props("icon") === "pi pi-pencil" && !button.props("label"))!
    .trigger("click");
  await flushPromises();
  await selectLayout("checkbox-label-0", "left");
  await click("Save Changes");
  expect(component.field_schema.fields?.[0]?.checkboxLabelPosition).toBe("left");
  wrapper.unmount();
  await openEditor();
  await selectLayout("checkbox-label-0", "default");
  await click("Save");
  expect(component.field_schema.fields?.[0]?.checkboxLabelPosition).toBeUndefined();
  expect(component.field_schema.fields?.[0]?.key).toBe("included");
});
it("saves Compact for newly created components", async () => {
  mocks.route.params.componentId = "new";
  mocks.create.mockResolvedValue({ data: { id: 8 } });
  await openEditor();
  const nameInput = wrapper.find('input[placeholder="Internal name (for organizing the library)"]');
  await nameInput.setValue("New coverage");
  await selectLayout("component-layout", "compact");
  await click("Save");
  expect(mocks.create).toHaveBeenCalledWith(
    expect.objectContaining({ field_schema: expect.objectContaining({ layout: "compact" }) }),
  );
});
it("preserves Compact in the step editor and allows switching it back to Standard", async () => {
  component.field_schema.layout = "compact";
  wrapper = mount(StepBuilderStepPage, { global });
  await flushPromises();
  await wrapper
    .findAllComponents(Button)
    .find((button) => button.props("icon") === "pi pi-pencil" && !button.props("label"))!
    .trigger("click");
  await flushPromises();
  const dialog = wrapper.findAllComponents(Dialog).find((item) => item.props("visible"))!;
  expect(dialog.exists()).toBe(true);
  expect(
    wrapper
      .findAllComponents(Select)
      .find((item) => item.props("inputId") === "step-component-layout")
      ?.props("modelValue"),
  ).toBe("compact");
  await click("Save Changes");
  expect(component.field_schema.layout).toBe("compact");
  await wrapper
    .findAllComponents(Button)
    .find((button) => button.props("icon") === "pi pi-pencil" && !button.props("label"))!
    .trigger("click");
  await flushPromises();
  await selectLayout("step-component-layout", "standard");
  await click("Save Changes");
  expect(component.field_schema.layout).toBe("standard");
  expect(component.field_schema.fields?.[0]?.key).toBe("limit");
});
