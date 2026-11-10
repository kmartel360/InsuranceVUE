import { describe, expect, it } from "vite-plus/test";
import type { CoverageField } from "./coverageBuilderApi";
import {
  activeFields,
  activeOutput,
  answerErrors,
  blankDraft,
  fieldsOf,
  isAnswers,
  move,
  newField,
  newGroup,
  newSection,
} from "./definition";

function form() {
  const definition = blankDraft().definition;
  const section = newSection(),
    group = newGroup();
  const check: CoverageField = {
    ...newField(),
    key: "included",
    label: "Included",
    type: "checkbox" as const,
  };
  const limit = {
    ...newField(),
    key: "limit",
    label: "Limit",
    required: true,
    type: "currency" as const,
    show_when: { field_id: check.id, operator: "equals" as const, value: true },
  };
  group.fields.push(check, limit);
  section.groups.push(group);
  definition.sections.push(section);
  return { definition, check, limit };
}
describe("rewrite answer semantics", () => {
  it("retains hidden answers but excludes them from active output and validation", () => {
    const { definition, check, limit } = form();
    const answers = { [check.id]: false, [limit.id]: 250000 };
    expect(activeOutput(definition, answers)).toEqual({ included: false });
    expect(answerErrors(definition, answers)).toEqual({});
    expect(answers[limit.id]).toBe(250000);
    answers[check.id] = true;
    expect(activeOutput(definition, answers)).toEqual({ included: true, limit: 250000 });
  });
  it("validates only visible fields and accepts zero numeric values", () => {
    const { definition, check, limit } = form();
    expect(answerErrors(definition, { [check.id]: true })).toEqual({
      [limit.id]: "This field is required.",
    });
    expect(answerErrors(definition, { [check.id]: true, [limit.id]: 0 })).toEqual({});
  });
  it("does not let retained answers on hidden controllers activate dependants", () => {
    const { definition, check, limit } = form();
    const third = {
      ...newField(),
      key: "detail",
      show_when: { field_id: limit.id, operator: "truthy" as const },
    };
    definition.sections[0]!.groups[0]!.fields.push(third);
    expect(
      activeFields(definition, { [check.id]: false, [limit.id]: 100 }).map((f) => f.id),
    ).toEqual([check.id]);
  });
  it("does not consider an unanswered checkbox an explicit no", () => {
    const { definition, check, limit } = form();
    limit.show_when.value = false;
    expect(activeFields(definition, {}).map((f) => f.id)).toEqual([check.id]);
    expect(activeFields(definition, { [check.id]: false })).toHaveLength(2);
  });
  it("rejects circular and missing references instead of silently showing fields", () => {
    const { definition, check, limit } = form();
    check.show_when = { field_id: limit.id, operator: "truthy" };
    expect(() => activeFields(definition, {})).toThrow("Circular");
    check.show_when.field_id = "missing";
    expect(() => activeOutput(definition, {})).toThrow("missing field");
  });
  it("uses stable option values rather than labels and rejects removed choices", () => {
    const { definition, check } = form();
    check.type = "select";
    check.options = [{ id: crypto.randomUUID(), label: "Included", value: "yes" }];
    expect(answerErrors(definition, { [check.id]: "old" })[check.id]).toBe(
      "Choose a current option.",
    );
    expect(activeOutput(definition, { [check.id]: "yes" })).toEqual({ included: "yes" });
  });
  it("keeps stable field identities and answers across group reordering and label edits", () => {
    const { definition, check, limit } = form();
    const original = fieldsOf(definition).map((f) => f.id);
    const group = definition.sections[0]!.groups[0]!;
    move(group.fields, 1, -1);
    limit.label = "Replacement value";
    expect(fieldsOf(definition).map((f) => f.id)).toEqual(original.reverse());
    expect(activeOutput(definition, { [check.id]: true, [limit.id]: 123 })).toEqual({
      included: true,
      limit: 123,
    });
  });
  it("accepts only flat primitive answer maps for preview messaging", () => {
    expect(isAnswers({ a: true, b: null, c: 0, d: "value" })).toBe(true);
    expect(isAnswers({ a: { nested: true } })).toBe(false);
    expect(isAnswers([true])).toBe(false);
    expect(isAnswers({ a: Infinity })).toBe(false);
  });
});
