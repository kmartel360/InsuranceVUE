import { afterEach, expect, it } from "vite-plus/test";
import { mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Checkbox from "primevue/checkbox";
import Renderer from "./CoverageRewriteRenderer.vue";
import { blankDraft, newField, newGroup, newSection } from "../services/definition";
let wrapper: VueWrapper;
afterEach(() => wrapper?.unmount());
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
