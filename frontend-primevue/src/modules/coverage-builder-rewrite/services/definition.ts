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
  OutputValue,
  Province,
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
];
/** Select and radio share options, stored values and condition semantics, so published fields may swap between them. */
export const isChoiceType = (type: string) => type === "select" || type === "radio";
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
  const picker = fieldsOf(definition).find((item) => item.id === source.picker_field_id);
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
export const newGroup = (kind: GroupKind = "fields"): CoverageGroup => ({
  id: crypto.randomUUID(),
  title: kind === "table" ? "Coverages" : "New group",
  column: 1,
  tone: "neutral",
  kind,
  fields: [],
  ...(kind === "table" ? { table: newTable() } : {}),
});
export const newColumn = (label = "", key = "", type: TableColumnType = "text"): TableColumn => ({
  id: crypto.randomUUID(),
  key,
  label,
  type,
  options: [],
});
export const newRow = (): TableRow => ({
  id: crypto.randomUUID(),
  key: "",
  label: "",
  required: false,
  na_column_ids: [],
  option_overrides: [],
});
export const newTable = (): CoverageTable => ({
  row_header: "Coverage",
  included_column: true,
  included_label: "Included",
  columns: [
    newColumn("Deductible", "deductible", "currency"),
    newColumn("Limit", "limit", "currency"),
  ],
  rows: [],
});
/** Fills defaults for drafts saved before tones, coverage tables, radio layouts and address/member fields existed. */
export function normalizeDefinition(definition: CoverageDefinition): CoverageDefinition {
  for (const section of definition.sections)
    for (const group of section.groups) {
      group.tone ??= "neutral";
      group.kind ??= "fields";
      group.fields ??= [];
      for (const field of group.fields) {
        field.radio_layout ??= "horizontal";
        field.address_line2 ??= true;
        field.default_province ??= null;
        field.member_default ??= "primary_insured";
        field.source ??= null;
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
  options: [],
});
export const fieldsOf = (definition: CoverageDefinition) =>
  definition.sections.flatMap((section) => section.groups.flatMap((group) => group.fields));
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
export const rowIncluded = (table: CoverageTable, row: TableRow, answers: Answers) =>
  !table.included_column || answers[includedKey(row.id)] === true;
/** IDs whose data key, type or stored value become immutable once published. */
export function identityIds(definition: CoverageDefinition) {
  const identities = new Set<string>();
  const options = new Set<string>();
  const addOptions = (items: CoverageOption[]) => items.forEach((option) => options.add(option.id));
  for (const field of fieldsOf(definition)) {
    identities.add(field.id);
    addOptions(field.options);
  }
  for (const table of tablesOf(definition)) {
    for (const column of table.columns) {
      identities.add(column.id);
      addOptions(column.options);
    }
    for (const row of table.rows) {
      identities.add(row.id);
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
): Answers {
  const fields = fieldsOf(definition);
  const result: Answers = { ...answers };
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
  return Object.fromEntries(Object.entries(answers).filter(([key]) => !pickers.has(key)));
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
  return rule.operator === "equals"
    ? value === rule.value
    : rule.operator === "not_equals"
      ? value !== undefined && value !== null && value !== rule.value
      : rule.operator === "truthy"
        ? value !== undefined && value !== null && value !== "" && value !== false && value !== 0
        : value === false || value === 0 || value === "";
}
/** Expects effective answers (see `effectiveAnswers`). */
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
      result = isVisible(source) && matches(rule, controllerValue(source, rule, answers));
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
    const rule = row.show_when;
    const controller = rule && lookup.get(rule.field_id);
    if (rule && !controller) throw new Error("A visibility rule references a missing field.");
    if (
      !rule ||
      (controller &&
        visible.has(rule.field_id) &&
        matches(rule, controllerValue(controller, rule, answers)))
    )
      result.add(row.id);
  }
  return result;
}
export function activeOutput(
  definition: CoverageDefinition,
  rawAnswers: Answers,
  context?: SourceContext | null,
): Record<string, OutputValue> {
  const answers = effectiveAnswers(definition, rawAnswers, context);
  const fields = activeFields(definition, answers);
  const visible = new Set(fields.map((field) => field.id));
  const rows = activeRows(definition, answers, fields);
  const output: Record<string, OutputValue> = {};
  for (const group of definition.sections.flatMap((section) => section.groups)) {
    if (group.kind === "table" && group.table) {
      const table = group.table;
      for (const row of table.rows) {
        if (!row.key || !rows.has(row.id)) continue;
        const value: Record<string, Answer> = {};
        const included = answers[includedKey(row.id)];
        if (table.included_column && included !== undefined) value.included = included;
        if (rowIncluded(table, row, answers))
          for (const column of table.columns) {
            const answer = answers[cellKey(row.id, column.id)];
            if (column.key && !isNotApplicable(row, column) && answer !== undefined)
              value[column.key] = answer;
          }
        if (Object.keys(value).length) output[row.key] = value;
      }
      continue;
    }
    for (const field of group.fields) {
      if (!field.key || !visible.has(field.id)) continue;
      if (field.type === "address") {
        const value = addressValue(field, answers);
        if (addressAnswered(value)) output[field.key] = { ...value };
      } else if (answers[field.id] !== undefined) output[field.key] = answers[field.id]!;
    }
  }
  return output;
}
function valueError(type: string, value: Answer | undefined, options: CoverageOption[]) {
  if (value === undefined || value === null || value === "") return "";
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
      const picker = fieldsOf(definition).find((item) => item.id === source.picker_field_id);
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
): Record<string, string> {
  const errors: Record<string, string> = {};
  const answers = effectiveAnswers(definition, rawAnswers, context);
  const fields = activeFields(definition, answers);
  for (const field of fields) {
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
        (field.type === "checkbox" && value !== true))
    ) {
      errors[field.id] =
        field.type === "member" && !context
          ? "Load an account to choose a member."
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
