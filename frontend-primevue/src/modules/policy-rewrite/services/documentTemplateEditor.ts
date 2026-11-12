import {
  catalogueScopesForPurpose,
  REWRITE_DOCUMENT_CONTRACT_TYPES,
  type RewriteDocumentCatalogueField,
  type RewriteDocumentContractType,
  type RewriteDocumentFieldType,
  type RewriteDocumentFileType,
  type RewriteDocumentInputField,
  type RewriteDocumentInputType,
  type RewriteDocumentPurpose,
} from "@/services/policyRewriteDocumentsApi";
import type { FormSummary } from "@/modules/coverage-builder-rewrite/services/formsApi";

const titleCase = (value: string): string =>
  value
    .split("_")
    .filter(Boolean)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");

// ─── Where a template applies ────────────────────────────────────────────────

export interface TemplateScope {
  contract_type: RewriteDocumentContractType | null;
  line_of_business_id: number | null;
  form_id?: number | null;
  form_version?: number | null;
  form_name?: string | null;
}

export interface ScopeLine {
  id: number;
  name: string;
  coverage_type: string | null;
  coverage_template_id: number | null;
  coverage_builder_rewrite_form_id?: number | null;
  business_segment?: string | null;
}

export interface ScopeOption {
  label: string;
  value: string;
}

export interface ScopeOptionGroup {
  label: string;
  items: ScopeOption[];
}

const EVERY_POLICY: TemplateScope = { contract_type: null, line_of_business_id: null };

/** Keep the source explicit even when the same line supports multiple contract shapes. */
export function scopeValue(scope: TemplateScope): string {
  if (scope.contract_type === "form" && scope.form_id && scope.form_version)
    return `form:${scope.form_id}:${scope.form_version}`;
  if (scope.contract_type && scope.line_of_business_id !== null)
    return `type:${scope.contract_type}:line:${scope.line_of_business_id}`;
  if (scope.line_of_business_id !== null) return `line:${scope.line_of_business_id}`;
  if (scope.contract_type !== null) return `type:${scope.contract_type}`;
  return "all";
}

export function scopeFromValue(value: string): TemplateScope {
  const [kind, rest, third, fourth] = value.split(":");
  if (
    kind === "form" &&
    Number.isSafeInteger(Number(rest)) &&
    Number(rest) > 0 &&
    Number.isSafeInteger(Number(third)) &&
    Number(third) > 0
  )
    return {
      contract_type: "form",
      line_of_business_id: null,
      form_id: Number(rest),
      form_version: Number(third),
    };
  if (kind === "line") {
    const id = Number(rest);
    if (Number.isInteger(id) && id >= 1) return { contract_type: null, line_of_business_id: id };
  }
  const contractType = REWRITE_DOCUMENT_CONTRACT_TYPES.find((type) => type.value === rest);
  if (kind === "type" && contractType) {
    return {
      contract_type: contractType.value,
      line_of_business_id:
        third === "line" && Number.isSafeInteger(Number(fourth)) && Number(fourth) > 0
          ? Number(fourth)
          : null,
    };
  }
  return { ...EVERY_POLICY };
}

/**
 * Select options for where a template applies. `current` keeps a template's own line
 * selectable even when the line list no longer offers it (for example a retired line).
 */
export function scopeOptions(
  lines: readonly ScopeLine[],
  current?: { scope: TemplateScope; lineName: string | null },
  forms: readonly Pick<FormSummary, "id" | "name" | "versions">[] = [],
): ScopeOptionGroup[] {
  const groups: ScopeOptionGroup[] = [
    { label: "Shared", items: [{ label: "Shared / all sources", value: "all" }] },
    {
      label: "Prebuilt sources",
      items: REWRITE_DOCUMENT_CONTRACT_TYPES.filter(
        (type) => !["form", "template"].includes(type.value),
      ).map((type) => ({
        label: type.label,
        value: `type:${type.value}`,
      })),
    },
    {
      label: "Forms · published versions",
      items: forms.flatMap((form) =>
        form.versions.map((version) => ({
          label: `${version.name} · v${version.number}`,
          value: `form:${form.id}:${version.number}`,
        })),
      ),
    },
    {
      label: "Legacy source",
      items: [{ label: "Legacy coverage-template lines", value: "type:template" }],
    },
  ];
  const lineItems: ScopeOption[] = lines.flatMap((line) => {
    const sources = REWRITE_DOCUMENT_CONTRACT_TYPES.filter(
      (type) =>
        (type.value === "commercial" &&
          line.business_segment === "commercial" &&
          !["auto", "home"].includes(line.coverage_type ?? "")) ||
        (["auto", "home"].includes(type.value) && type.value === line.coverage_type) ||
        (type.value === "template" && line.coverage_template_id !== null),
    );
    return sources.map((source) => ({
      label: `${source.label} · ${line.name}`,
      value: `type:${source.value}:line:${line.id}`,
    }));
  });
  if (lineItems.length > 0) groups.push({ label: "Line of business", items: lineItems });
  if (current) {
    const value = scopeValue(current.scope);
    if (!groups.some((group) => group.items.some((item) => item.value === value)))
      groups.push({
        label: "Saved source",
        items: [{ label: scopeLabel(current.scope, current.lineName), value }],
      });
  }
  return groups;
}

export function scopeLabel(scope: TemplateScope, lineName: string | null): string {
  if (scope.contract_type === "form")
    return `Forms · ${scope.form_name ?? `Form #${scope.form_id}`} · v${scope.form_version}`;
  if (scope.contract_type !== null && scope.line_of_business_id !== null)
    return `${REWRITE_DOCUMENT_CONTRACT_TYPES.find((type) => type.value === scope.contract_type)?.label ?? scope.contract_type} · ${lineName ?? `Line #${scope.line_of_business_id}`}`;
  if (scope.line_of_business_id !== null) return lineName ?? `Line #${scope.line_of_business_id}`;
  if (scope.contract_type !== null) {
    return (
      REWRITE_DOCUMENT_CONTRACT_TYPES.find((type) => type.value === scope.contract_type)?.label ??
      scope.contract_type
    );
  }
  return "Shared / all sources";
}

/** What a scope means for the fields a template can map. */
export function scopeHelp(value: string): string {
  return value === "all"
    ? "Usable across all sources. Common policy, insured, insurer and mailing-address fields are available."
    : "Common fields are always available, plus fields from this source. Forms match the selected published version.";
}

// ─── Indexed mapping paths ───────────────────────────────────────────────────
// The catalogue marks repeated items with `[]` (contract.drivers[].first_name). A saved
// mapping needs a concrete zero-based index (contract.drivers[0].first_name); the editor
// shows people one-based item numbers.

export function indexCount(source: string): number {
  return source.split("[]").length - 1;
}

/** One label per repeated level, e.g. `["Drivers", "Claims"]`. */
export function indexLabels(source: string): string[] {
  return source
    .split(".")
    .filter((segment) => segment.endsWith("[]"))
    .map((segment) => titleCase(segment.slice(0, -2)));
}

export function buildMappedPath(source: string, items: readonly (number | null)[]): string | null {
  if (items.length !== indexCount(source)) return null;
  if (!items.every((item) => item !== null && Number.isInteger(item) && item >= 1)) return null;
  let position = 0;
  return source.replace(/\[\]/g, () => `[${(items[position++] as number) - 1}]`);
}

export function parseMappedPath(path: string): { source: string; items: number[] } {
  const items: number[] = [];
  const source = path.replace(/\[(\d+)\]/g, (_match, index: string) => {
    items.push(Number(index) + 1);
    return "[]";
  });
  return { source, items };
}

// ─── Mapping options ─────────────────────────────────────────────────────────

export interface MappingOption {
  path: string;
  label: string;
  type: RewriteDocumentFieldType;
}

export interface MappingOptionGroup {
  label: string;
  items: MappingOption[];
}

const FIXED_GROUPS: Record<string, { label: string; rank: number }> = {
  policy: { label: "Policy", rank: 0 },
  insureds: { label: "Named insureds", rank: 1 },
  addresses: { label: "Addresses", rank: 2 },
  company: { label: "Insurer & line", rank: 3 },
  line: { label: "Insurer & line", rank: 3 },
  change: { label: "Policy change", rank: 5 },
  cancellation: { label: "Cancellation", rank: 6 },
};
const CONTRACT_RANK = 4;
const INPUT_GROUP = { label: "One-off inputs", rank: 7 };
const UNKNOWN_RANK = 8;

const withoutMarker = (segment: string): string => segment.replace(/\[\]$/, "");

function placeInGroup(field: RewriteDocumentCatalogueField): {
  group: string;
  rank: number;
  label: string;
} {
  const segments = field.path.split(".");
  const root = withoutMarker(segments[0]);
  if (root !== "contract") {
    const fixed = FIXED_GROUPS[root];
    return {
      group: fixed?.label ?? titleCase(root),
      rank: fixed?.rank ?? UNKNOWN_RANK,
      label: field.label,
    };
  }
  if (segments.length <= 2) return { group: "Contract", rank: CONTRACT_RANK, label: field.label };
  // Builder-backed contracts group by their published section/page key.
  const groupIndex =
    ["values", "policy_answers"].includes(segments[1]!) && segments.length > 3 ? 2 : 1;
  const via = segments
    .slice(groupIndex + 1, -1)
    .map((segment) => titleCase(withoutMarker(segment)));
  return {
    group: titleCase(withoutMarker(segments[groupIndex])),
    rank: CONTRACT_RANK,
    label: [...via, field.label].join(" › "),
  };
}

const INPUT_VALUE_TYPE: Record<
  Exclude<RewriteDocumentInputType, "entity">,
  RewriteDocumentFieldType
> = { text: "string", date: "date", number: "number", checkbox: "boolean" };

const CONTACT_PARTS = [
  ["name", "Name"],
  ["address1", "Address 1"],
  ["address2", "Address 2"],
  ["city", "City"],
  ["province", "Province"],
  ["postal_code", "Postal Code"],
] as const;

function inputOptions(fields: readonly RewriteDocumentInputField[]): MappingOption[] {
  return fields
    .filter((field) => field.key !== "")
    .flatMap((field): MappingOption[] => {
      const label = field.label.trim() || field.key;
      if (field.type === "entity") {
        return CONTACT_PARTS.map(([part, partLabel]) => ({
          path: `input.${field.key}.${part}`,
          label: `${label} › ${partLabel}`,
          type: "string",
        }));
      }
      return [{ path: `input.${field.key}`, label, type: INPUT_VALUE_TYPE[field.type] }];
    });
}

/**
 * Fields a template of this purpose may map to one value each. Lists are left out because a
 * mapping fills a single value, and fields only another letter supplies are left out because
 * the server refuses them.
 */
export function mappingOptionGroups(
  catalogue: readonly RewriteDocumentCatalogueField[],
  purpose: RewriteDocumentPurpose,
  inputFields: readonly RewriteDocumentInputField[],
): MappingOptionGroup[] {
  const scopes = new Set(catalogueScopesForPurpose(purpose));
  const groups = new Map<string, { rank: number; items: MappingOption[] }>();
  const add = (label: string, rank: number, option: MappingOption) => {
    const group = groups.get(label) ?? { rank, items: [] };
    group.items.push(option);
    groups.set(label, group);
  };
  for (const field of catalogue) {
    if (!scopes.has(field.scope) || field.type === "array") continue;
    const placed = placeInGroup(field);
    add(placed.group, placed.rank, { path: field.path, label: placed.label, type: field.type });
  }
  for (const option of inputOptions(inputFields)) add(INPUT_GROUP.label, INPUT_GROUP.rank, option);
  return [...groups.entries()]
    .sort(([, a], [, b]) => a.rank - b.rank)
    .map(([label, { items }]) => ({ label, items }));
}

export function allowedSources(groups: readonly MappingOptionGroup[]): Set<string> {
  return new Set(groups.flatMap((group) => group.items.map((item) => item.path)));
}

// ─── Mapping rows ────────────────────────────────────────────────────────────

export interface MappingRow {
  /** The Word variable or PDF form field being filled. */
  target: string;
  /** Catalogue path with `[]` placeholders, or null while unmapped. */
  source: string | null;
  /** One-based item number for each `[]` in `source`; null while left blank. */
  items: (number | null)[];
  /** A saved mapping for a field the file no longer has. */
  unused: boolean;
}

export type RowStatus = "ok" | "unmapped" | "incomplete" | "unavailable" | "unused";

// Word templates read these namespaces straight from the context, so only other variable
// names need a mapping. Matches the namespaces the server reserves.
const CONTEXT_NAMESPACES = new Set([
  "policy",
  "insureds",
  "addresses",
  "company",
  "line",
  "commission_basis",
  "contract",
  "change",
  "cancellation",
  "input",
]);

export function mappingRows(
  fileType: RewriteDocumentFileType,
  templateFields: readonly string[],
  mappings: Readonly<Record<string, string>>,
): MappingRow[] {
  const targets =
    fileType === "docx"
      ? templateFields.filter((name) => !CONTEXT_NAMESPACES.has(name))
      : [...templateFields];
  const rowFor = (target: string, unused: boolean): MappingRow => {
    const saved = mappings[target];
    const parsed = saved === undefined ? null : parseMappedPath(saved);
    return { target, source: parsed?.source ?? null, items: parsed?.items ?? [], unused };
  };
  const known = new Set(targets);
  return [
    ...targets.map((target) => rowFor(target, false)),
    ...Object.keys(mappings)
      .filter((target) => !known.has(target))
      .map((target) => rowFor(target, true)),
  ];
}

/** The saved mappings: complete rows only, since an unused or half-filled row maps nothing. */
export function mappingsFromRows(rows: readonly MappingRow[]): Record<string, string> {
  const mappings: Record<string, string> = {};
  for (const row of rows) {
    if (row.unused || row.source === null) continue;
    const path = buildMappedPath(row.source, row.items);
    if (path !== null) mappings[row.target] = path;
  }
  return mappings;
}

/** Choosing a field starts every repeated level on its first item. */
export function withSource(row: MappingRow, source: string | null): MappingRow {
  const items = source === null ? [] : Array.from({ length: indexCount(source) }, () => 1);
  return { ...row, source, items };
}

export function withItem(row: MappingRow, position: number, value: number | null): MappingRow {
  return { ...row, items: row.items.map((item, index) => (index === position ? value : item)) };
}

export function rowStatus(row: MappingRow, allowed: ReadonlySet<string>): RowStatus {
  if (row.unused) return "unused";
  if (row.source === null) return "unmapped";
  if (!allowed.has(row.source)) return "unavailable";
  return buildMappedPath(row.source, row.items) === null ? "incomplete" : "ok";
}

// ─── One-off input fields ────────────────────────────────────────────────────

export const MAX_INPUT_FIELDS = 100;

const INPUT_KEY = /^[A-Za-z][A-Za-z0-9_]{0,63}$/;
const MAX_KEY_LENGTH = 64;
const MAX_LABEL_LENGTH = 160;

export function newInputField(): RewriteDocumentInputField {
  return {
    key: "",
    label: "",
    type: "text",
    required: false,
    sensitive: false,
    entity_type: null,
    multiple: false,
  };
}

/** A key a person would pick for this label, made unique among `existingKeys`. */
export function suggestInputKey(label: string, existingKeys: readonly string[]): string {
  let base = label
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
  if (base === "") return "";
  if (!/^[a-z]/.test(base)) base = `field_${base}`;
  const fit = (suffix: string) => `${base.slice(0, MAX_KEY_LENGTH - suffix.length)}${suffix}`;
  let key = fit("");
  for (let attempt = 2; existingKeys.includes(key); attempt += 1) key = fit(`_${attempt}`);
  return key;
}

/** A contact input names its source and is never masked; only text can be sensitive. */
export function withInputType(
  field: RewriteDocumentInputField,
  type: RewriteDocumentInputType,
): RewriteDocumentInputField {
  return {
    ...field,
    type,
    entity_type: type === "entity" ? "additional_interest" : null,
    multiple: false,
    sensitive: type === "text" ? field.sensitive : false,
  };
}

export interface InputFieldProblems {
  key?: string;
  label?: string;
}

/** One entry per field, in order; an empty entry means the field is valid. */
export function inputFieldProblems(
  fields: readonly RewriteDocumentInputField[],
): InputFieldProblems[] {
  const seen = new Set<string>();
  return fields.map((field) => {
    const problems: InputFieldProblems = {};
    const label = field.label.trim();
    if (label === "") problems.label = "Enter a label.";
    else if (label.length > MAX_LABEL_LENGTH) problems.label = "Use 160 characters or fewer.";
    if (field.key === "") problems.key = "Enter a key.";
    else if (!INPUT_KEY.test(field.key)) {
      problems.key =
        "Start with a letter, then use letters, numbers or underscores (64 characters at most).";
    } else if (seen.has(field.key)) problems.key = "Keys must be unique.";
    seen.add(field.key);
    return problems;
  });
}
