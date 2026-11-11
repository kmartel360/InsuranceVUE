import type {
  AddressType,
  AddressValue,
  Answer,
  Answers,
  ComponentDraft,
  CoverageDefinition,
  CoverageField,
  CoverageGroup,
  CoverageOption,
  CoverageSection,
  CoverageTable,
  FieldSource,
  FieldType,
  GroupKind,
  GroupTone,
  OutputRecord,
  OutputValue,
  Province,
  RepeatSettings,
  RowInput,
  SourceContext,
  SourceEntity,
  SourceMember,
  TableColumn,
  TableColumnType,
  TableRow,
  VisibilityRule,
} from "./coverageBuilderApi";

export const MAX_TABLE_COLUMNS = 6;
export const MAX_TABLE_ROWS = 100;
export const MAX_ROW_INPUTS = 3;
export const MAX_REPEAT_ITEMS = 25;
export const MAX_LINE_FIELDS = 6;
export const MAX_TITLE_FIELDS = 3;
export const groupTones: { label: string; value: GroupTone }[] = [
  { label: "Neutral", value: "neutral" },
  { label: "Blue", value: "blue" },
  { label: "Green", value: "green" },
  { label: "Amber", value: "amber" },
  { label: "Rose", value: "rose" },
  { label: "Violet", value: "violet" },
];
export const columnTypes: { label: string; value: TableColumnType }[] = [
  { label: "Text", value: "text" },
  { label: "Number", value: "number" },
  { label: "Currency", value: "currency" },
  { label: "Select", value: "select" },
];

export const fieldTypes: { label: string; value: FieldType }[] = [
  { label: "Text", value: "text" },
  { label: "Long text", value: "textarea" },
  { label: "Number", value: "number" },
  { label: "Currency", value: "currency" },
  { label: "Date", value: "date" },
  { label: "Checkbox", value: "checkbox" },
  { label: "Select", value: "select" },
  { label: "Radio buttons", value: "radio" },
  { label: "Address", value: "address" },
  { label: "Member picker", value: "member" },
  { label: "Checkbox group", value: "checkbox_group" },
  { label: "Label only", value: "label" },
  { label: "Blank row", value: "spacer" },
];
export const isAnswerField = (field: CoverageField) =>
  field.type !== "spacer" && field.type !== "label";
/** Select and radio share options, stored values and condition semantics, so published fields may swap between them. */
export const isChoiceType = (type: string) => type === "select" || type === "radio";
/** Field types that own options; checkbox groups answer with the list of ticked option values. */
export const isOptionType = (type: string) => isChoiceType(type) || type === "checkbox_group";
export const labelDisplays: { label: string; value: CoverageField["label_display"] }[] = [
  { label: "Show", value: "visible" },
  { label: "Hide, keep its space", value: "hidden" },
  { label: "Hide, input uses full width", value: "hidden_full_width" },
];
export const rowInputTypes: { label: string; value: RowInput["type"] }[] = [
  { label: "Text", value: "text" },
  { label: "Number", value: "number" },
  { label: "Currency", value: "currency" },
];
export const repeatLayouts: { label: string; value: RepeatSettings["layout"] }[] = [
  { label: "Stacked blocks", value: "stacked" },
  { label: "One line per item", value: "line" },
];
/** Items listed one per line render their fields side by side, so only compact types fit. */
export const lineFieldTypes = new Set<FieldType>([
  "text",
  "number",
  "currency",
  "date",
  "select",
  "checkbox",
  "member",
]);
/** Answers that can name a repeating item, e.g. "Vehicle 1 · 2019 Honda Civic". */
export const titleFieldTypes = new Set<FieldType>([
  "text",
  "number",
  "currency",
  "date",
  "select",
  "radio",
]);
export const radioLayouts: { label: string; value: CoverageField["radio_layout"] }[] = [
  { label: "Horizontal", value: "horizontal" },
  { label: "Vertical", value: "vertical" },
];
export const provinces: { label: string; value: Province }[] = [
  { label: "Alberta", value: "AB" },
  { label: "British Columbia", value: "BC" },
  { label: "Manitoba", value: "MB" },
  { label: "New Brunswick", value: "NB" },
  { label: "Newfoundland and Labrador", value: "NL" },
  { label: "Nova Scotia", value: "NS" },
  { label: "Northwest Territories", value: "NT" },
  { label: "Nunavut", value: "NU" },
  { label: "Ontario", value: "ON" },
  { label: "Prince Edward Island", value: "PE" },
  { label: "Quebec", value: "QC" },
  { label: "Saskatchewan", value: "SK" },
  { label: "Yukon", value: "YT" },
];
const provinceCodes = new Set<string>(provinces.map((province) => province.value));
export const isProvince = (value: unknown): value is Province =>
  typeof value === "string" && provinceCodes.has(value);
/** Address answers are stored per part, like table cells, so every answer stays a primitive. */
export const addressParts = ["address1", "address2", "city", "province", "postal_code"] as const;
export type AddressPart = (typeof addressParts)[number];
export const addressKey = (fieldId: string, part: AddressPart) => `${fieldId}:${part}`;
export const addressPartLabels: Record<AddressPart, string> = {
  address1: "Street address",
  address2: "Address line 2",
  city: "City",
  province: "Province",
  postal_code: "Postal code",
};
const completeAddressParts = ["address1", "city", "province", "postal_code"] as const;
const POSTAL_CODE = /^([A-Z]\d[A-Z])\s*(\d[A-Z]\d)$/;
export const isPostalCode = (value: string) => POSTAL_CODE.test(value.trim().toUpperCase());
/** Formats Canadian postal codes as `A1A 1A1`; anything else is only trimmed and upper-cased. */
export function formatPostalCode(value: string) {
  const text = value.trim().toUpperCase();
  const match = POSTAL_CODE.exec(text);
  return match ? `${match[1]} ${match[2]}` : text;
}

export type SourceValueType = "text" | "date" | "address";
export interface SourceAttribute {
  value: string;
  label: string;
  type: SourceValueType;
}
export const sourceEntities: { label: string; value: SourceEntity }[] = [
  { label: "Account", value: "account" },
  { label: "Member", value: "member" },
];
export const sourceAttributes: Record<SourceEntity, SourceAttribute[]> = {
  account: [
    { value: "customer_code", label: "Customer code", type: "text" },
    { value: "name", label: "Account name", type: "text" },
    { value: "phone", label: "Primary phone", type: "text" },
    { value: "email", label: "Primary email", type: "text" },
    { value: "address", label: "Address", type: "address" },
  ],
  member: [
    { value: "name", label: "Full or company name", type: "text" },
    { value: "first_name", label: "First name", type: "text" },
    { value: "last_name", label: "Last name", type: "text" },
    { value: "date_of_birth", label: "Date of birth", type: "date" },
    { value: "relationship", label: "Relationship", type: "text" },
    { value: "phone", label: "Primary phone", type: "text" },
    { value: "email", label: "Primary email", type: "text" },
    { value: "address", label: "Address", type: "address" },
  ],
};
export const addressTypes: { label: string; value: AddressType }[] = [
  { label: "Primary", value: "primary" },
  { label: "Mailing", value: "mailing" },
  { label: "Home", value: "home" },
  { label: "Billing", value: "billing" },
];
export const memberDefaults: { label: string; value: CoverageField["member_default"] }[] = [
  { label: "Primary insured", value: "primary_insured" },
  { label: "Nobody", value: "none" },
];
/** Field types that can be locked to account or member data. */
export const isLockableType = (type: FieldType): type is SourceValueType =>
  type === "text" || type === "date" || type === "address";
export const sourceAttribute = (source: FieldSource) =>
  sourceAttributes[source.entity]?.find((attribute) => attribute.value === source.attribute);
/** A field is locked only while its source reads a value of the field's own type. */
export const isLocked = (field: CoverageField) =>
  !!field.source && sourceAttribute(field.source)?.type === field.type;
export function sourceCaption(field: CoverageField, definition: CoverageDefinition) {
  const source = field.source;
  const attribute = source && sourceAttribute(source);
  if (!source || !attribute) return "";
  const what =
    attribute.type === "address" && source.address_type && source.address_type !== "primary"
      ? `${addressTypes.find((type) => type.value === source.address_type)?.label} address`
      : attribute.label;
  if (source.entity === "account") return `From account · ${what}`;
  const pickerId = source.picker_field_id && templateId(source.picker_field_id);
  const picker = fieldsOf(definition).find((item) => item.id === pickerId);
  return `From ${picker?.label.trim() || "member"} · ${what}`;
}
const memberTypeLabels: Record<string, string> = {
  insured: "Insured",
  entity: "Business",
  contact: "Contact",
};
export const memberOptions = (context: SourceContext | null | undefined) =>
  (context?.members ?? []).map((member) => ({
    value: member.id,
    label: member.name ?? "Unnamed member",
    detail: [memberTypeLabels[member.member_type] ?? member.member_type, member.relationship]
      .filter(Boolean)
      .join(" · "),
  }));
export function isSourceContext(value: unknown): value is SourceContext {
  if (!value || typeof value !== "object") return false;
  const context = value as Partial<SourceContext>;
  return (
    !!context.account &&
    typeof context.account === "object" &&
    Array.isArray(context.members) &&
    (context.primary_insured_id === null || typeof context.primary_insured_id === "number")
  );
}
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
export const newRepeat = (): RepeatSettings => ({
  key: "",
  item_label: "Item",
  min_items: 1,
  max_items: 10,
  layout: "stacked",
  title_field_ids: [],
});
export const newGroup = (kind: GroupKind = "fields"): CoverageGroup => ({
  id: crypto.randomUUID(),
  title: kind === "table" ? "Coverages" : kind === "repeat" ? "Repeating items" : "New group",
  column: 1,
  span: false,
  field_columns: 1,
  field_layout: "rows",
  tone: "neutral",
  kind,
  fields: [],
  ...(kind === "table" ? { table: newTable() } : {}),
  ...(kind === "repeat" ? { repeat: newRepeat() } : {}),
});
export const newColumn = (label = "", key = "", type: TableColumnType = "text"): TableColumn => ({
  id: crypto.randomUUID(),
  key,
  label,
  type,
  use_grouping: false,
  options: [],
});
export const newRow = (type: NonNullable<TableRow["type"]> = "coverage"): TableRow => ({
  id: crypto.randomUUID(),
  type,
  ...(type === "spacer" ? { included_checkbox: false } : {}),
  key: "",
  label: "",
  required: false,
  na_column_ids: [],
  option_overrides: [],
  inputs: [],
});
export const newRowInput = (): RowInput => ({
  id: crypto.randomUUID(),
  key: "",
  label: "",
  type: "number",
  unit: "",
  use_grouping: false,
});
export const newTable = (): CoverageTable => ({
  row_header: "Coverage",
  included_column: true,
  included_label: "Included",
  included_position: "left",
  columns: [
    newColumn("Deductible", "deductible", "currency"),
    newColumn("Limit", "limit", "currency"),
  ],
  rows: [],
});
/** Fills defaults for drafts saved before later contract additions (tones through repeating groups) existed. */
export function normalizeDefinition(definition: CoverageDefinition): CoverageDefinition {
  for (const section of definition.sections)
    for (const group of section.groups) {
      group.tone ??= "neutral";
      group.kind ??= "fields";
      group.span ??= false;
      group.field_columns ??= 1;
      group.fields ??= [];
      for (const field of group.fields) {
        field.radio_layout ??= "horizontal";
        field.address_line2 ??= true;
        field.default_province ??= null;
        field.member_default ??= "primary_insured";
        field.source ??= null;
        field.label_display ??= "visible";
        field.column ??= 1;
        field.unit ??= "";
        field.use_grouping ??= false;
      }
      if (group.table) {
        // Tables saved before the position setting drew their checkbox column on the right.
        group.table.included_position ??= "right";
        for (const column of group.table.columns) column.use_grouping ??= false;
        for (const row of group.table.rows) {
          row.type ??= "coverage";
          row.inputs ??= [];
          for (const input of row.inputs) {
            input.unit ??= "";
            input.use_grouping ??= false;
          }
        }
      }
    }
  return definition;
}
export const newField = (): CoverageField => ({
  id: crypto.randomUUID(),
  key: "",
  label: "",
  type: "text",
  required: false,
  checkbox_label_position: "left",
  radio_layout: "horizontal",
  address_line2: true,
  default_province: null,
  member_default: "primary_insured",
  source: null,
  label_display: "visible",
  column: 1,
  cell_span: 1,
  new_line: false,
  unit: "",
  use_grouping: false,
  options: [],
});
export interface FieldCell {
  field: CoverageField;
  start: number;
  span: number;
}
/** Layout is resolved before visibility, so answering a question cannot move its neighbours. */
export function fieldLines(
  fields: CoverageField[],
  columns: CoverageGroup["field_columns"],
  layout: CoverageGroup["field_layout"],
): FieldCell[][] {
  if (layout !== "rows" && columns === 2) {
    const split = [1, 2].map((column) => fields.filter((field) => (field.column ?? 1) === column));
    if (split.every((list) => list.some((field) => field.type !== "spacer")))
      return Array.from({ length: Math.max(...split.map((list) => list.length)) }, (_, index) =>
        split.flatMap((list, col) =>
          list[index] ? [{ field: list[index]!, start: col + 1, span: 1 }] : [],
        ),
      );
  }
  const lines: FieldCell[][] = [];
  let next: number = columns;
  for (const field of fields) {
    const span =
      layout !== "rows" || field.cell_span === "full"
        ? columns
        : Math.min(field.cell_span ?? 1, columns);
    if (field.new_line || next + span > columns) {
      lines.push([]);
      next = 0;
    }
    lines.at(-1)!.push({ field, start: next + 1, span });
    next += span;
  }
  return lines;
}
/** Called on the first layout edit; legacy definitions otherwise remain byte-for-byte compatible. */
export function useRowLayout(group: CoverageGroup): boolean {
  if (group.field_layout === "rows") return true;
  const fields: CoverageField[] = [];
  for (const line of fieldLines(group.fields, group.field_columns, group.field_layout)) {
    let next = 1;
    for (const cell of line) {
      while (next < cell.start) {
        fields.push({ ...newField(), type: "spacer", new_line: next === 1 });
        next++;
      }
      fields.push({
        ...cell.field,
        column: 1,
        cell_span: cell.span === group.field_columns ? "full" : 1,
        new_line: next === 1,
      });
      next += cell.span;
    }
  }
  if (fields.length > 50) return false;
  group.fields = fields;
  group.field_layout = "rows";
  return true;
}
export const groupsOf = (definition: CoverageDefinition) =>
  definition.sections.flatMap((section) => section.groups);
/** Every field in the definition, including repeating item templates and blank rows. */
export const fieldsOf = (definition: CoverageDefinition) =>
  groupsOf(definition).flatMap((group) => group.fields);
export const repeatGroupsOf = (definition: CoverageDefinition) =>
  groupsOf(definition).filter((group) => group.kind === "repeat");
/** The repeating group a field belongs to, if any. */
export const repeatGroupOf = (definition: CoverageDefinition, fieldId: string) =>
  repeatGroupsOf(definition).find((group) => group.fields.some((field) => field.id === fieldId));
/** Fields outside repeating groups, whose answers are keyed by the field ID itself. */
export const topFieldsOf = (definition: CoverageDefinition) =>
  groupsOf(definition).flatMap((group) => (group.kind === "repeat" ? [] : group.fields));
/**
 * Fields that may control `ownerId` (a field or table row): top-level answer fields, plus
 * fields in the owner's own repeating group. Blank rows hold no answer.
 */
export function allowedControllers(definition: CoverageDefinition, ownerId: string) {
  const scope = repeatGroupOf(definition, ownerId);
  return groupsOf(definition)
    .flatMap((group) => (group.kind !== "repeat" || group === scope ? group.fields : []))
    .filter((field) => isAnswerField(field) && field.id !== ownerId);
}
/**
 * The first reference that crosses a repeating group's boundary after a structural edit (moving a
 * field, converting a group): "rule" for a visibility rule, "picker" for a locked field's member
 * picker, or "" when every reference stays in scope.
 */
export function scopeProblem(definition: CoverageDefinition): "rule" | "picker" | "" {
  const reachable = (ownerId: string) =>
    new Set(allowedControllers(definition, ownerId).map((field) => field.id));
  for (const owner of [...fieldsOf(definition), ...rowsOf(definition)])
    if (owner.show_when && !reachable(owner.id).has(owner.show_when.field_id)) return "rule";
  for (const field of fieldsOf(definition)) {
    const picker = field.source?.picker_field_id;
    if (picker && !reachable(field.id).has(picker)) return "picker";
  }
  return "";
}
export const scopeMessages = {
  rule: "A visibility rule can't read a field inside a different repeating group. Change the rule first.",
  picker:
    "A locked field can't read a member picker inside a different repeating group. Change its data source first.",
} as const;
/** Answers for repeating groups: the item ID list, and per-item fields keyed `itemId:fieldId`. */
export const itemsKey = (groupId: string) => `${groupId}:items`;
export const itemFieldId = (itemId: string, fieldId: string) => `${itemId}:${fieldId}`;
/** The definition field a runtime field ID came from. */
export const templateId = (id: string) => id.slice(id.lastIndexOf(":") + 1);
/** Unanswered groups start with their minimum number of items, using stable IDs. */
export function repeatItems(group: CoverageGroup, answers: Answers): string[] {
  const stored = answers[itemsKey(group.id)];
  if (Array.isArray(stored)) return stored;
  return Array.from(
    { length: group.repeat?.min_items ?? 0 },
    (_, index) => `${group.id}-item-${index + 1}`,
  );
}
export const addRepeatItem = (group: CoverageGroup, answers: Answers): Answers => ({
  ...answers,
  [itemsKey(group.id)]: [...repeatItems(group, answers), crypto.randomUUID()],
});
/** Removing an item drops its answers too; nothing else can refer to them. */
export function removeRepeatItem(group: CoverageGroup, answers: Answers, itemId: string): Answers {
  const prefix = `${itemId}:`;
  const next = Object.fromEntries(
    Object.entries(answers).filter(([key]) => !key.startsWith(prefix)),
  );
  next[itemsKey(group.id)] = repeatItems(group, answers).filter((id) => id !== itemId);
  return next;
}
/**
 * One repeating item's fields, with IDs and same-group references scoped to the item so the
 * regular visibility, source and validation rules apply to it unchanged.
 */
export function itemFields(group: CoverageGroup, itemId: string): CoverageField[] {
  const local = new Set(group.fields.map((field) => field.id));
  const scoped = (id: string) => (local.has(id) ? itemFieldId(itemId, id) : id);
  return group.fields.map((field) => ({
    ...field,
    id: itemFieldId(itemId, field.id),
    source: field.source?.picker_field_id
      ? { ...field.source, picker_field_id: scoped(field.source.picker_field_id) }
      : field.source,
    ...(field.show_when
      ? { show_when: { ...field.show_when, field_id: scoped(field.show_when.field_id) } }
      : {}),
  }));
}
/** Top-level fields plus every repeating item's fields, as answered. */
export const runtimeFields = (definition: CoverageDefinition, answers: Answers) =>
  groupsOf(definition).flatMap((group) =>
    group.kind === "repeat"
      ? repeatItems(group, answers).flatMap((itemId) => itemFields(group, itemId))
      : group.fields,
  );
const currencyFormat = new Intl.NumberFormat("en-CA", {
  style: "currency",
  currency: "CAD",
  maximumFractionDigits: 0,
});
/** Numbered item heading plus its title answers, e.g. "Vehicle 1 · 2019 Honda Civic". */
export function itemTitle(group: CoverageGroup, itemId: string, index: number, answers: Answers) {
  const label = `${group.repeat?.item_label.trim() || "Item"} ${index + 1}`;
  const parts = (group.repeat?.title_field_ids ?? []).flatMap((fieldId) => {
    const field = group.fields.find((candidate) => candidate.id === fieldId);
    const value = answers[itemFieldId(itemId, fieldId)];
    if (!field || value === undefined || value === null || typeof value === "boolean") return [];
    if (Array.isArray(value)) return [];
    if (isChoiceType(field.type))
      return [field.options.find((option) => option.value === value)?.label || String(value)];
    if (field.type === "currency" && typeof value === "number")
      return [currencyFormat.format(value)];
    const text = String(value).trim();
    return text ? [text] : [];
  });
  return parts.length ? `${label} · ${parts.join(" ")}` : label;
}
export const tablesOf = (definition: CoverageDefinition) =>
  definition.sections.flatMap((section) =>
    section.groups.flatMap((group) => (group.kind === "table" && group.table ? [group.table] : [])),
  );
export const rowsOf = (definition: CoverageDefinition) =>
  tablesOf(definition).flatMap((table) => table.rows);
export const cellKey = (rowId: string, columnId: string) => `${rowId}:${columnId}`;
export const includedKey = (rowId: string) => `${rowId}:included`;
export const isNotApplicable = (row: TableRow, column: TableColumn) =>
  row.na_column_ids.includes(column.id);
export const effectiveOptions = (row: TableRow, column: TableColumn): CoverageOption[] =>
  row.option_overrides.find((override) => override.column_id === column.id)?.options ??
  column.options;
export const rowHasIncluded = (table: CoverageTable, row: TableRow) =>
  row.type !== "spacer" && (row.included_checkbox ?? table.included_column);
export const rowIncluded = (table: CoverageTable, row: TableRow, answers: Answers) =>
  row.type !== "spacer" && (!rowHasIncluded(table, row) || answers[includedKey(row.id)] === true);
/** IDs whose data key, type or stored value become immutable once published. */
export function identityIds(definition: CoverageDefinition) {
  const identities = new Set<string>();
  const options = new Set<string>();
  const addOptions = (items: CoverageOption[]) => items.forEach((option) => options.add(option.id));
  for (const group of repeatGroupsOf(definition)) identities.add(group.id);
  for (const field of fieldsOf(definition)) {
    if (!isAnswerField(field)) continue;
    identities.add(field.id);
    addOptions(field.options);
  }
  for (const table of tablesOf(definition)) {
    for (const column of table.columns) {
      identities.add(column.id);
      addOptions(column.options);
    }
    for (const row of table.rows) {
      if (row.type === "spacer") continue;
      identities.add(row.id);
      row.inputs.forEach((input) => identities.add(input.id));
      row.option_overrides.forEach((override) => addOptions(override.options));
    }
  }
  return { identities, options };
}
export function move<T>(items: T[], index: number, delta: number) {
  const destination = index + delta;
  if (destination < 0 || destination >= items.length) return;
  const [item] = items.splice(index, 1);
  if (item !== undefined) items.splice(destination, 0, item);
}
function memberFor(
  source: FieldSource,
  answers: Answers,
  context: SourceContext | null | undefined,
) {
  const id = source.picker_field_id ? answers[source.picker_field_id] : undefined;
  return typeof id === "number" ? context?.members.find((member) => member.id === id) : undefined;
}
const memberText: Record<string, (member: SourceMember) => string | null> = {
  name: (member) => member.name,
  first_name: (member) => member.first_name,
  last_name: (member) => member.last_name,
  date_of_birth: (member) => member.date_of_birth,
  relationship: (member) => member.relationship,
  phone: (member) => member.phone,
  email: (member) => member.email,
};
const accountText: Record<string, (account: SourceContext["account"]) => string | null> = {
  customer_code: (account) => account.customer_code,
  name: (account) => account.name,
  phone: (account) => account.phone,
  email: (account) => account.email,
};
function sourceValue(
  field: CoverageField,
  answers: Answers,
  context: SourceContext | null | undefined,
): string | AddressValue | null {
  const source = field.source;
  if (!source || !context) return null;
  if (source.entity === "account")
    return source.attribute === "address"
      ? context.account.address
      : (accountText[source.attribute]?.(context.account) ?? null);
  const member = memberFor(source, answers, context);
  if (!member) return null;
  return source.attribute === "address"
    ? member.addresses[source.address_type ?? "primary"]
    : (memberText[source.attribute]?.(member) ?? null);
}
/**
 * Answers as the form sees them: untouched member pickers start on the primary insured,
 * untouched provinces use the field default, and locked fields show account/member values.
 * Raw answers are never modified, so changing the account re-resolves everything.
 */
export function effectiveAnswers(
  definition: CoverageDefinition,
  answers: Answers,
  context?: SourceContext | null,
  frozenLockedAnswers?: Answers,
): Answers {
  const result: Answers = { ...answers, ...frozenLockedAnswers };
  const fields = runtimeFields(definition, result);
  for (const field of fields) {
    if (
      field.type === "member" &&
      result[field.id] === undefined &&
      field.member_default === "primary_insured" &&
      context?.primary_insured_id != null
    )
      result[field.id] = context.primary_insured_id;
    const province = addressKey(field.id, "province");
    if (
      field.type === "address" &&
      !isLocked(field) &&
      result[province] === undefined &&
      field.default_province
    )
      result[province] = field.default_province;
  }
  for (const field of fields) {
    if (!isLocked(field)) continue;
    if (Object.hasOwn(frozenLockedAnswers ?? {}, field.id)) {
      if (field.type === "address") {
        for (const part of addressParts) {
          const key = addressKey(field.id, part);
          if (typeof frozenLockedAnswers?.[key] === "string" && frozenLockedAnswers[key]) {
            result[key] = frozenLockedAnswers[key];
          } else {
            delete result[key];
          }
        }
      }
      continue;
    }
    const value = sourceValue(field, result, context);
    if (field.type === "address")
      for (const part of addressParts) {
        const key = addressKey(field.id, part);
        const partValue = value && typeof value === "object" ? value[part] : null;
        if (partValue) result[key] = partValue;
        else delete result[key];
      }
    else if (typeof value === "string" && value) result[field.id] = value;
    else delete result[field.id];
  }
  return result;
}
/** Clears member picker choices so they fall back to their defaults for a newly loaded account. */
export function withoutMemberChoices(definition: CoverageDefinition, answers: Answers): Answers {
  const pickers = new Set(
    fieldsOf(definition)
      .filter((field) => field.type === "member")
      .map((field) => field.id),
  );
  // Repeating item pickers are keyed `itemId:fieldId`.
  return Object.fromEntries(
    Object.entries(answers).filter(([key]) => !pickers.has(templateId(key))),
  );
}
export function addressValue(field: CoverageField, answers: Answers): AddressValue {
  const read = (part: AddressPart) => {
    const value = answers[addressKey(field.id, part)];
    return typeof value === "string" && value.trim() ? value.trim() : null;
  };
  const province = read("province");
  const postal = read("postal_code");
  return {
    address1: read("address1"),
    address2: isLocked(field) || field.address_line2 ? read("address2") : null,
    city: read("city"),
    province: isProvince(province) ? province : null,
    postal_code: postal && formatPostalCode(postal),
  };
}
/** The province alone (often a default) doesn't make an address answered. */
export const addressAnswered = (value: AddressValue) =>
  !!(value.address1 || value.address2 || value.city || value.postal_code);
/** Display lines such as `1 Main St` / `Ottawa, ON K1A 0B1`. */
export function addressLines(value: AddressValue) {
  const region = [value.province, value.postal_code].filter(Boolean).join(" ");
  const locality = [value.city, region].filter(Boolean).join(", ");
  return [value.address1, value.address2, locality].filter((line): line is string => !!line);
}
function controllerValue(field: CoverageField, rule: VisibilityRule, answers: Answers) {
  if (field.type === "address")
    return rule.operator === "truthy" || rule.operator === "falsy"
      ? addressAnswered(addressValue(field, answers))
      : answers[addressKey(field.id, "province")];
  if (field.type === "member") return answers[field.id] !== undefined && answers[field.id] !== null;
  return answers[field.id];
}
function matches(rule: VisibilityRule, value: Answer | undefined) {
  // Checkbox groups: unanswered matches nothing, like the other types.
  if (Array.isArray(value)) {
    const included = typeof rule.value === "string" && value.includes(rule.value);
    return rule.operator === "contains"
      ? included
      : rule.operator === "not_contains"
        ? !included
        : rule.operator === "truthy"
          ? value.length > 0
          : rule.operator === "falsy" && value.length === 0;
  }
  if (rule.operator === "contains" || rule.operator === "not_contains") return false;
  return rule.operator === "equals"
    ? value === rule.value
    : rule.operator === "not_equals"
      ? value !== undefined && value !== null && value !== rule.value
      : rule.operator === "truthy"
        ? value !== undefined && value !== null && value !== "" && value !== false && value !== 0
        : value === false || value === 0 || value === "";
}
export type RuleOperator = VisibilityRule["operator"];
/** Operators that carry a comparison value; the others only test whether the controller is answered. */
export const comparesValue = (operator: RuleOperator) =>
  operator === "equals" ||
  operator === "not_equals" ||
  operator === "contains" ||
  operator === "not_contains";
const plainOperators: RuleOperator[] = ["equals", "not_equals", "truthy", "falsy"];
/** Member pickers only say whether someone is chosen; addresses compare their province; checkbox groups check included options. */
export function operatorChoices(
  field: CoverageField | undefined,
): { label: string; value: RuleOperator }[] {
  if (field?.type === "member")
    return [
      { label: "Member chosen", value: "truthy" },
      { label: "No member chosen", value: "falsy" },
    ];
  if (field?.type === "address")
    return [
      { label: "Province is", value: "equals" },
      { label: "Province is not", value: "not_equals" },
      { label: "Address entered", value: "truthy" },
      { label: "Address empty", value: "falsy" },
    ];
  if (field?.type === "checkbox_group")
    return [
      { label: "includes", value: "contains" },
      { label: "doesn't include", value: "not_contains" },
      { label: "Any selected", value: "truthy" },
      { label: "None selected", value: "falsy" },
    ];
  return plainOperators.map((operator) => ({ label: operator, value: operator }));
}
export function comparisonValue(field: CoverageField | undefined): string | number | boolean {
  if (field?.type === "checkbox") return true;
  if (field?.type === "number" || field?.type === "currency") return 0;
  if (field?.type === "address") return field.default_province ?? "ON";
  if (field && isOptionType(field.type)) return field.options[0]?.value ?? "";
  return "";
}
/** The starting condition when a controller is picked. */
export function initialCondition(field: CoverageField | undefined): {
  operator: RuleOperator;
  value?: string | number | boolean;
} {
  if (field?.type === "member") return { operator: "truthy" };
  return {
    operator: field?.type === "checkbox_group" ? "contains" : "equals",
    value: comparisonValue(field),
  };
}
/** Truthy and falsy rules must not carry a comparison value, so it's dropped or restored with the operator. */
export function withOperator<T extends VisibilityRule>(
  rule: T,
  operator: RuleOperator,
  field: CoverageField | undefined,
): T {
  const { value, ...rest } = rule;
  return (
    comparesValue(operator)
      ? { ...rest, operator, value: value !== undefined ? value : comparisonValue(field) }
      : { ...rest, operator }
  ) as T;
}
export function visibilityMatches(field: CoverageField, rule: VisibilityRule, answers: Answers) {
  return matches(rule, controllerValue(field, rule, answers));
}
/** Whether `rule` stays valid once its controller is `field`, e.g. after the controller's type changes. */
export function ruleFits(rule: VisibilityRule, field: CoverageField) {
  if (!isAnswerField(field)) return false;
  if (!operatorChoices(field).some((choice) => choice.value === rule.operator)) return false;
  if (!comparesValue(rule.operator)) return true;
  if (field.type === "address") return isProvince(rule.value);
  return typeof rule.value === typeof comparisonValue(field);
}
/** Expects effective answers (see `effectiveAnswers`). */
export function activeFields(definition: CoverageDefinition, answers: Answers): CoverageField[] {
  const fields = runtimeFields(definition, answers);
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
      result = isVisible(source) && visibilityMatches(source, rule, answers);
    }
    visiting.delete(field.id);
    visible.set(field.id, result);
    return result;
  }
  return fields.filter(isVisible);
}
/** Table rows are controlled only by regular fields, so they cannot form cycles. Expects effective answers. */
export function activeRows(
  definition: CoverageDefinition,
  answers: Answers,
  fields = activeFields(definition, answers),
): Set<string> {
  const lookup = new Map(fieldsOf(definition).map((field) => [field.id, field]));
  const visible = new Set(fields.map((field) => field.id));
  const result = new Set<string>();
  for (const row of rowsOf(definition)) {
    if (row.type === "spacer") continue;
    const rule = row.show_when;
    const controller = rule && lookup.get(rule.field_id);
    if (rule && !controller) throw new Error("A visibility rule references a missing field.");
    if (
      !rule ||
      (controller && visible.has(rule.field_id) && visibilityMatches(controller, rule, answers))
    )
      result.add(row.id);
  }
  return result;
}
export function activeOutput(
  definition: CoverageDefinition,
  rawAnswers: Answers,
  context?: SourceContext | null,
  frozenLockedAnswers?: Answers,
): Record<string, OutputValue> {
  const answers = effectiveAnswers(definition, rawAnswers, context, frozenLockedAnswers);
  const fields = activeFields(definition, answers);
  const visible = new Set(fields.map((field) => field.id));
  const rows = activeRows(definition, answers, fields);
  const output: Record<string, OutputValue> = {};
  const writeFields = (target: OutputRecord, fields: CoverageField[]) => {
    for (const field of fields) {
      if (!isAnswerField(field) || !field.key || !visible.has(field.id)) continue;
      if (field.type === "address") {
        const value = addressValue(field, answers);
        if (addressAnswered(value)) target[field.key] = { ...value };
      } else if (answers[field.id] !== undefined) target[field.key] = answers[field.id]!;
    }
  };
  for (const group of groupsOf(definition)) {
    if (group.kind === "table" && group.table) {
      const table = group.table;
      for (const row of table.rows) {
        if (!row.key || !rows.has(row.id)) continue;
        const value: Record<string, Answer> = {};
        const included = answers[includedKey(row.id)];
        if (rowHasIncluded(table, row) && included !== undefined) value.included = included;
        if (rowIncluded(table, row, answers)) {
          for (const input of row.inputs) {
            const answer = answers[input.id];
            if (input.key && answer !== undefined) value[input.key] = answer;
          }
          for (const column of table.columns) {
            const answer = answers[cellKey(row.id, column.id)];
            if (column.key && !isNotApplicable(row, column) && answer !== undefined)
              value[column.key] = answer;
          }
        }
        if (Object.keys(value).length) output[row.key] = value;
      }
      continue;
    }
    if (group.kind === "repeat" && group.repeat) {
      // Every item is listed, even an empty one, so item positions stay meaningful.
      if (group.repeat.key)
        output[group.repeat.key] = repeatItems(group, answers).map((itemId) => {
          const item: OutputRecord = {};
          writeFields(item, itemFields(group, itemId));
          return item;
        });
      continue;
    }
    writeFields(output as OutputRecord, group.fields);
  }
  return output;
}
function valueError(type: string, value: Answer | undefined, options: CoverageOption[]) {
  if (value === undefined || value === null || value === "") return "";
  if (type === "checkbox_group")
    return Array.isArray(value) &&
      value.every((item) => options.some((option) => option.value === item))
      ? ""
      : "Choose current options.";
  if (Array.isArray(value)) return "Enter a single value.";
  if (isChoiceType(type) && !options.some((option) => option.value === value))
    return "Choose a current option.";
  if (
    (type === "number" || type === "currency") &&
    (typeof value !== "number" || !Number.isFinite(value))
  )
    return "Enter a valid number.";
  return "";
}
const joinWords = (words: string[]) =>
  words.length < 2 ? (words[0] ?? "") : `${words.slice(0, -1).join(", ")} and ${words.at(-1)}`;
function addressErrors(field: CoverageField, answers: Answers) {
  const errors: Record<string, string> = {};
  const value = addressValue(field, answers);
  if (field.required || addressAnswered(value))
    for (const part of completeAddressParts)
      if (!value[part])
        errors[addressKey(field.id, part)] =
          part === "province"
            ? "Choose a province."
            : `Enter the ${addressPartLabels[part].toLowerCase()}.`;
  if (value.postal_code && !isPostalCode(value.postal_code))
    errors[addressKey(field.id, "postal_code")] = "Enter a postal code like A1A 1A1.";
  return errors;
}
/** Locked fields can't be edited, so a required one explains which record is missing the value. */
function lockedError(
  field: CoverageField,
  answers: Answers,
  context: SourceContext | null | undefined,
  definition: CoverageDefinition,
) {
  const source = field.source!;
  if (!context) return "Load an account to fill this field.";
  let owner = "The account";
  if (source.entity === "member") {
    const member = memberFor(source, answers, context);
    if (!member) {
      const pickerId = source.picker_field_id && templateId(source.picker_field_id);
      const picker = fieldsOf(definition).find((item) => item.id === pickerId);
      return `Choose a member in ${picker?.label.trim() || "the member picker"}.`;
    }
    owner = member.name ?? "This member";
  }
  const update = `Update the ${source.entity}.`;
  if (field.type === "address") {
    const value = addressValue(field, answers);
    const missing = completeAddressParts.filter((part) => !value[part]);
    if (!missing.length) return "";
    const what =
      missing.length === completeAddressParts.length
        ? "address"
        : joinWords(missing.map((part) => addressPartLabels[part].toLowerCase()));
    return `${owner} has no ${what} on file. ${update}`;
  }
  return answers[field.id]
    ? ""
    : `${owner} has no ${sourceAttribute(source)!.label.toLowerCase()} on file. ${update}`;
}
export function answerErrors(
  definition: CoverageDefinition,
  rawAnswers: Answers,
  context?: SourceContext | null,
  frozenLockedAnswers?: Answers,
): Record<string, string> {
  const errors: Record<string, string> = {};
  const answers = effectiveAnswers(definition, rawAnswers, context, frozenLockedAnswers);
  const fields = activeFields(definition, answers);
  for (const field of fields) {
    if (!isAnswerField(field)) continue;
    if (isLocked(field)) {
      const problem = field.required ? lockedError(field, answers, context, definition) : "";
      if (problem) errors[field.id] = problem;
      continue;
    }
    if (field.type === "address") {
      Object.assign(errors, addressErrors(field, answers));
      continue;
    }
    const value = answers[field.id];
    if (
      field.required &&
      (value === undefined ||
        value === null ||
        (typeof value === "string" && !value.trim()) ||
        (field.type === "checkbox" && value !== true) ||
        (field.type === "checkbox_group" && Array.isArray(value) && !value.length))
    ) {
      errors[field.id] =
        field.type === "member" && !context
          ? "Load an account to choose a member."
          : field.type === "checkbox_group"
            ? "Choose at least one option."
            : "This field is required.";
    } else if (
      field.type === "member" &&
      value != null &&
      !context?.members.some((member) => member.id === value)
    ) {
      errors[field.id] = "Choose a member on this account.";
    } else {
      const problem = valueError(field.type, value, field.options);
      if (problem) errors[field.id] = problem;
    }
  }
  const rows = activeRows(definition, answers, fields);
  for (const table of tablesOf(definition))
    for (const row of table.rows) {
      if (!rows.has(row.id) || !rowIncluded(table, row, answers)) continue;
      for (const input of row.inputs) {
        const value = answers[input.id];
        if (
          row.required &&
          (value === undefined || value === null || (typeof value === "string" && !value.trim()))
        )
          errors[input.id] = "Required.";
        else {
          const problem = valueError(input.type, value, []);
          if (problem) errors[input.id] = problem;
        }
      }
      for (const column of table.columns) {
        if (isNotApplicable(row, column)) continue;
        const key = cellKey(row.id, column.id);
        const value = answers[key];
        if (
          row.required &&
          (value === undefined || value === null || (typeof value === "string" && !value.trim()))
        )
          errors[key] = "Required.";
        else {
          const problem = valueError(column.type, value, effectiveOptions(row, column));
          if (problem) errors[key] = problem;
        }
      }
    }
  for (const group of repeatGroupsOf(definition)) {
    const settings = group.repeat;
    if (!settings) continue;
    const count = repeatItems(group, answers).length;
    const noun = (n: number) => itemNoun(settings.item_label, n);
    if (count < settings.min_items)
      errors[itemsKey(group.id)] =
        `Add at least ${settings.min_items} ${noun(settings.min_items)}.`;
    else if (count > settings.max_items)
      errors[itemsKey(group.id)] =
        `Keep at most ${settings.max_items} ${noun(settings.max_items)}.`;
  }
  return errors;
}
/** "Vehicle" → "vehicle" / "vehicles"; acronyms such as "ATV" keep their case. */
export function itemNoun(label: string, count: number) {
  const trimmed = label.trim() || "Item";
  const word = trimmed === trimmed.toUpperCase() ? trimmed : trimmed.toLowerCase();
  if (count === 1) return word;
  if (word === word.toUpperCase()) return `${word}s`;
  if (/[^aeiou]y$/.test(word)) return `${word.slice(0, -1)}ies`;
  if (/(s|x|z|ch|sh)$/.test(word)) return `${word}es`;
  return `${word}s`;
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
        (typeof item === "number" && Number.isFinite(item)) ||
        (Array.isArray(item) && item.every((entry) => typeof entry === "string")),
    )
  );
}
