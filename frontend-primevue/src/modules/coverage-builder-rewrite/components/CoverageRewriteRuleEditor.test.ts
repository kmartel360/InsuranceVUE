import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Select from "primevue/select";
import type { CoverageField, VisibilityRule } from "../services/coverageBuilderApi";
import { newField } from "../services/definition";
import RuleEditor from "./CoverageRewriteRuleEditor.vue";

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
const features: CoverageField = {
  ...newField(),
  key: "features",
  label: "Protection",
  type: "checkbox_group",
  options: [
    { id: "a", label: "Alarm", value: "alarm" },
    { id: "s", label: "Sprinklers", value: "sprinkler" },
  ],
};
const selects = () => wrapper.findAllComponents(Select);
it("starts checkbox group rules on an included option and offers its options", async () => {
  wrapper = mount(RuleEditor, {
    props: { rule: undefined, fields: [features] },
    global: { plugins: [PrimeVue] },
  });
  selects()[0]!.vm.$emit("update:modelValue", features.id);
  const rule = wrapper.emitted("change")![0]![0] as VisibilityRule;
  expect(rule).toEqual({ field_id: features.id, operator: "contains", value: "alarm" });
  await wrapper.setProps({ rule });
  const [, operator, value] = selects();
  expect(
    (operator!.props("options") as { label: string; value: string }[]).map((item) => item.value),
  ).toEqual(["contains", "not_contains", "truthy", "falsy"]);
  expect(value!.props("options")).toEqual(features.options);
  operator!.vm.$emit("update:modelValue", "truthy");
  expect(wrapper.emitted("change")![1]![0]).toEqual({ field_id: features.id, operator: "truthy" });
});
