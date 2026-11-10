import type {
  Answers,
  ComponentDraft,
  CoverageDefinition,
  CoverageField,
  CoverageGroup,
  CoverageSection,
  FieldType,
} from "./coverageBuilderApi";

export const fieldTypes: { label: string; value: FieldType }[] = [
  { label: "Text", value: "text" },
  { label: "Long text", value: "textarea" },
  { label: "Number", value: "number" },
  { label: "Currency", value: "currency" },
  { label: "Date", value: "date" },
  { label: "Checkbox", value: "checkbox" },
  { label: "Select", value: "select" },
];
export function blankDraft(): ComponentDraft {
  return {
    name: "",
    description: "",
    definition: { schema_version: 1, layout: "compact", sections: [] },
  };
}
export const newSection = (): CoverageSection => ({
  id: crypto.randomUUID(),
  title: "",
  columns: 2,
  groups: [],
});
export const newGroup = (): CoverageGroup => ({
  id: crypto.randomUUID(),
  title: "New group",
  column: 1,
  fields: [],
});
export const newField = (): CoverageField => ({
  id: crypto.randomUUID(),
  key: "",
  label: "",
  type: "text",
  required: false,
  checkbox_label_position: "left",
  options: [],
});
export const fieldsOf = (definition: CoverageDefinition) =>
  definition.sections.flatMap((section) => section.groups.flatMap((group) => group.fields));
export function move<T>(items: T[], index: number, delta: number) {
  const destination = index + delta;
  if (destination < 0 || destination >= items.length) return;
  const [item] = items.splice(index, 1);
  if (item !== undefined) items.splice(destination, 0, item);
}
export function activeFields(definition: CoverageDefinition, answers: Answers): CoverageField[] {
  const fields = fieldsOf(definition);
  const lookup = new Map(fields.map((field) => [field.id, field]));
  const visiting = new Set<string>();
  const visible = new Map<string, boolean>();
  function isVisible(field: CoverageField): boolean {
    if (visible.has(field.id)) return visible.get(field.id)!;
    if (visiting.has(field.id))
      throw new Error("Circular visibility rule. Remove the circular dependency before testing.");
    visiting.add(field.id);
    const rule = field.show_when;
    let result = true;
    if (rule) {
      const source = lookup.get(rule.field_id);
      if (!source) throw new Error("A visibility rule references a missing field.");
      const value = answers[source.id];
      result =
        isVisible(source) &&
        (rule.operator === "equals"
          ? value === rule.value
          : rule.operator === "not_equals"
            ? value !== undefined && value !== null && value !== rule.value
            : rule.operator === "truthy"
              ? value !== undefined &&
                value !== null &&
                value !== "" &&
                value !== false &&
                value !== 0
              : value === false || value === 0 || value === "");
    }
    visiting.delete(field.id);
    visible.set(field.id, result);
    return result;
  }
  return fields.filter(isVisible);
}
export function activeOutput(definition: CoverageDefinition, answers: Answers) {
  return Object.fromEntries(
    activeFields(definition, answers)
      .filter((field) => field.key && answers[field.id] !== undefined)
      .map((field) => [field.key, answers[field.id]]),
  );
}
export function answerErrors(
  definition: CoverageDefinition,
  answers: Answers,
): Record<string, string> {
  const errors: Record<string, string> = {};
  for (const field of activeFields(definition, answers)) {
    const value = answers[field.id];
    if (
      field.required &&
      (value === undefined ||
        value === null ||
        (typeof value === "string" && !value.trim()) ||
        (field.type === "checkbox" && value !== true))
    ) {
      errors[field.id] = "This field is required.";
    } else if (value !== undefined && value !== null && value !== "") {
      if (field.type === "select" && !field.options.some((option) => option.value === value))
        errors[field.id] = "Choose a current option.";
      if (
        ["number", "currency"].includes(field.type) &&
        (typeof value !== "number" || !Number.isFinite(value))
      )
        errors[field.id] = "Enter a valid number.";
    }
  }
  return errors;
}
export function isAnswers(value: unknown): value is Answers {
  return (
    !!value &&
    typeof value === "object" &&
    !Array.isArray(value) &&
    Object.values(value).every(
      (item) =>
        item === null ||
        ["string", "boolean"].includes(typeof item) ||
        (typeof item === "number" && Number.isFinite(item)),
    )
  );
}
