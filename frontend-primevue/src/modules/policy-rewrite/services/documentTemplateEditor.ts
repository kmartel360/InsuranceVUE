import {
  catalogueScopesForPurpose,
  REWRITE_DOCUMENT_CONTRACT_TYPES,
  REWRITE_DOCUMENT_SELECTION_TYPES,
  type RewriteDocumentCatalogueField,
  type RewriteDocumentContractType,
  type RewriteDocumentFieldType,
  type RewriteDocumentFileType,
  type RewriteDocumentInputField,
  type RewriteDocumentInputType,
  type RewriteDocumentPurpose,
  type RewriteDocumentSelectionType,
  type RewriteDocumentMapping,
  type RewritePdfMappingRule,
} from "@/services/policyRewriteDocumentsApi";
import type { FormSummary } from "@/modules/coverage-builder-rewrite/services/formsApi";
import {
  scoreVariableAgainstField,
  SUGGESTION_THRESHOLD,
} from "@/modules/document-templates/utils/fieldMatcher";

export function selectionOptions(
  contractType: RewriteDocumentContractType | null,
): { value: RewriteDocumentSelectionType; label: string }[] {
  return REWRITE_DOCUMENT_SELECTION_TYPES.filter(
    (option) =>
      option.value === "policy" ||
      (option.value === "vehicle" && contractType === "auto") ||
      (option.value === "location" &&
        ["home", "commercial", "garage_auto", "form"].includes(contractType ?? "")),
  );
}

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
          !["auto", "home", "garage_auto"].includes(line.coverage_type ?? "")) ||
        (["auto", "home", "garage_auto"].includes(type.value) &&
          type.value === line.coverage_type) ||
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

export function mappingSuggestions(target: string, groups: readonly MappingOptionGroup[]) {
  if (/^(undefined|null|field|text|checkbox|radio|button)[_\s\d]*$/i.test(target)) return [];
  const aliases: Record<string, string> = {
    account_customer_code: "policy.account_customer_code",
    account_primary_phone: "policy.account_primary_phone",
    broker_information_branch_name: "policy.broker_branch_name",
    broker_information_broker_name: "policy.broker_name",
    broker_information_broker_phone: "policy.broker_phone",
    broker_declaration_broker_printed_name: "policy.broker_name",
    document_generation_date: "policy.generation_date",
    insureds_1_company_name: "policy.named_insured_company_name",
    credit_consent_home_address: "contract.credit_consent.home_address_display",
    customer_information_current_policies_insurance_situation:
      "contract.customer_information.current_policies.insurance_situation",
    client_name: "policy.named_insureds_display",
    insured_name: "policy.named_insureds_display",
    named_insured: "policy.named_insureds_display",
    vehicle_insured: "selected_vehicle.year_make_model",
    vehicle_description: "selected_vehicle.year_make_model",
    insurance_company: "company.name",
    start_date: "policy.effective_date",
    expiration_date: "policy.expiry_date",
  };
  const normalized = target
    .replace(/([a-z])([A-Z])/g, "$1_$2")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_");
  return groups
    .flatMap((group) =>
      group.items
        .filter((field) => indexCount(field.path) === 0)
        .map((field) => ({
          ...field,
          label: `${group.label} › ${field.label}`,
          score:
            aliases[normalized] === field.path
              ? 1
              : scoreVariableAgainstField(target, field.path, field.label, group.label),
        })),
    )
    .filter((field) => field.score >= SUGGESTION_THRESHOLD)
    .sort((a, b) => b.score - a.score || a.path.localeCompare(b.path))
    .slice(0, 3);
}

const FIXED_GROUPS: Record<string, { label: string; rank: number }> = {
  policy: { label: "Policy", rank: 0 },
  selected_vehicle: { label: "Selected vehicle", rank: 1 },
  selected_location: { label: "Selected location", rank: 1 },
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
> = { text: "string", date: "date", number: "number", checkbox: "boolean", choice: "string" };

const CONTACT_PARTS = [
  ["name", "Name"],
  ["address1", "Address 1"],
  ["address2", "Address 2"],
  ["city", "City"],
  ["province", "Province"],
  ["city_province", "City, Province (combined)"],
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
  includeLists = false,
): MappingOptionGroup[] {
  const scopes = new Set(catalogueScopesForPurpose(purpose));
  const groups = new Map<string, { rank: number; items: MappingOption[] }>();
  const add = (label: string, rank: number, option: MappingOption) => {
    const group = groups.get(label) ?? { rank, items: [] };
    group.items.push(option);
    groups.set(label, group);
  };
  for (const field of catalogue) {
    if (!scopes.has(field.scope) || (!includeLists && field.type === "array")) continue;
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
  pendingData?: boolean;
  rules?: Omit<RewritePdfMappingRule, "source">;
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
  "selected_vehicle",
  "selected_location",
  "contract",
  "change",
  "cancellation",
  "input",
]);

export function mappingRows(
  fileType: RewriteDocumentFileType,
  templateFields: readonly string[],
  mappings: Readonly<Record<string, RewriteDocumentMapping>>,
): MappingRow[] {
  const targets =
    fileType === "docx"
      ? templateFields.filter((name) => !CONTEXT_NAMESPACES.has(name))
      : [...templateFields];
  const rowFor = (target: string, unused: boolean): MappingRow => {
    const saved = mappings[target];
    const parsed =
      saved === undefined
        ? null
        : parseMappedPath(typeof saved === "string" ? saved : saved.source);
    const row: MappingRow = {
      target,
      source: parsed?.source ?? null,
      items: parsed?.items ?? [],
      unused,
    };
    if (typeof saved === "object") {
      const { source: _source, ...rules } = saved;
      row.rules = rules;
    }
    return row;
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
export function mappingsFromRows(
  rows: readonly MappingRow[],
): Record<string, RewriteDocumentMapping> {
  const mappings: Record<string, RewriteDocumentMapping> = {};
  for (const row of rows) {
    if (row.unused || row.source === null) continue;
    const path = buildMappedPath(row.source, row.items);
    if (path !== null)
      mappings[row.target] =
        row.rules && Object.keys(row.rules).length ? { source: path, ...row.rules } : path;
  }
  return mappings;
}

/** Choosing a field starts every repeated level on its first item. */
export function withSource(row: MappingRow, source: string | null): MappingRow {
  const items = source === null ? [] : Array.from({ length: indexCount(source) }, () => 1);
  const next = { ...row, source, items };
  delete next.rules;
  const datePart = /_(day|month|year)$/.exec(row.target)?.[1];
  if (
    (datePart === "day" || datePart === "month" || datePart === "year") &&
    (source === "contract.credit_consent.date_of_birth" ||
      source === "contract.broker_declaration.applicant_since")
  ) {
    next.rules = { format: datePart };
  }
  if (source === "contract.liability.commercial_liability_type") {
    if (row.target.endsWith("_occurrence")) next.rules = { contains: "occurrence" };
    else if (row.target.endsWith("_claims_made")) next.rules = { contains: "claims_made" };
  }
  return next;
}

export function withItem(row: MappingRow, position: number, value: number | null): MappingRow {
  return { ...row, items: row.items.map((item, index) => (index === position ? value : item)) };
}

export function rowStatus(row: MappingRow, allowed: ReadonlySet<string>): RowStatus {
  if (row.unused) return "unused";
  if (row.source === null) return row.pendingData ? "incomplete" : "unmapped";
  if (!allowed.has(row.source)) return "unavailable";
  if (row.rules?.when && !allowed.has(parseMappedPath(row.rules.when).source)) return "unavailable";
  return buildMappedPath(row.source, row.items) === null ? "incomplete" : "ok";
}

function isMapping(value: unknown): value is RewriteDocumentMapping {
  if (typeof value === "string") return value.length > 0;
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const record: Record<string, unknown> = Object.fromEntries(Object.entries(value));
  if (typeof record.source !== "string" || !record.source) return false;
  const keys = new Set([
    "source",
    "format",
    "contains",
    "when",
    "when_value",
    "blank_if_missing",
    "option_map",
  ]);
  if (Object.keys(record).some((key) => !keys.has(key))) return false;
  if (
    record.format !== undefined &&
    (typeof record.format !== "string" ||
      !["raw", "yes_no", "day", "month", "year", "date", "currency", "number", "join"].includes(
        record.format,
      ))
  )
    return false;
  if (record.contains !== undefined && typeof record.contains !== "string") return false;
  if (record.when !== undefined && typeof record.when !== "string") return false;
  if (record.when_value !== undefined && (typeof record.when_value !== "string" || !record.when))
    return false;
  if (record.blank_if_missing !== undefined && typeof record.blank_if_missing !== "boolean")
    return false;
  if (
    record.option_map !== undefined &&
    (typeof record.option_map !== "object" ||
      record.option_map === null ||
      Array.isArray(record.option_map) ||
      Object.values(record.option_map).some((option) => typeof option !== "string"))
  )
    return false;
  return true;
}

export function importReviewedMappings(
  raw: unknown,
  rows: readonly MappingRow[],
  allowed: ReadonlySet<string>,
) {
  if (typeof raw !== "object" || raw === null || !("field_mappings" in raw)) {
    throw new Error("Import a JSON object containing field_mappings.");
  }
  const mappings = raw.field_mappings;
  if (typeof mappings !== "object" || mappings === null || Array.isArray(mappings)) {
    throw new Error("field_mappings must contain PDF field names and mapping rules.");
  }
  const entries = Object.entries(mappings);
  if (!entries.every(([, mapping]) => isMapping(mapping))) {
    throw new Error("The import contains an invalid mapping rule. Nothing was imported.");
  }
  const valid: Record<string, RewriteDocumentMapping> = {};
  for (const [target, mapping] of entries) if (isMapping(mapping)) valid[target] = mapping;
  const imported = mappingRows(
    "pdf_form",
    rows.map((row) => row.target),
    valid,
  );
  let added = 0;
  const next = rows.map((row) => {
    const candidate = imported.find((item) => item.target === row.target);
    if (row.unused || row.source !== null || !candidate || rowStatus(candidate, allowed) !== "ok")
      return row;
    added += 1;
    return candidate;
  });
  return { rows: next, added, skipped: entries.length - added };
}

const VALID_INPUT_TYPES = new Set<RewriteDocumentInputType>([
  "text",
  "date",
  "number",
  "checkbox",
  "entity",
  "choice",
]);

function parseImportedInputField(raw: unknown): RewriteDocumentInputField | null {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) return null;
  const rec = raw as Record<string, unknown>;
  if (
    typeof rec.key !== "string" ||
    !INPUT_KEY.test(rec.key) ||
    typeof rec.label !== "string" ||
    !rec.label.trim() ||
    typeof rec.type !== "string" ||
    !VALID_INPUT_TYPES.has(rec.type as RewriteDocumentInputType)
  ) {
    return null;
  }
  const type = rec.type as RewriteDocumentInputType;
  const field: RewriteDocumentInputField = {
    key: rec.key,
    label: rec.label.trim().slice(0, MAX_LABEL_LENGTH),
    type,
    required: rec.required === true,
    sensitive: type === "text" && rec.sensitive === true,
    entity_type: type === "entity" ? "additional_interest" : null,
    multiple: false,
  };
  if (typeof rec.section === "string" && rec.section.trim()) {
    field.section = rec.section.trim().slice(0, 100);
  }
  if (rec.width === "full" || rec.width === "half" || rec.width === "third") {
    field.width = rec.width;
  }
  if (typeof rec.help_text === "string" && rec.help_text.trim()) {
    field.help_text = rec.help_text.trim().slice(0, 500);
  }
  if (type === "choice") {
    if (!Array.isArray(rec.options) || rec.options.length === 0) return null;
    const options: { label: string; value: string }[] = [];
    for (const opt of rec.options) {
      if (
        typeof opt !== "object" ||
        opt === null ||
        typeof (opt as Record<string, unknown>).label !== "string" ||
        typeof (opt as Record<string, unknown>).value !== "string"
      ) {
        return null;
      }
      options.push({
        label: String((opt as Record<string, unknown>).label),
        value: String((opt as Record<string, unknown>).value),
      });
    }
    field.options = options;
  }
  if (type === "number") {
    if (typeof rec.min === "number" && Number.isFinite(rec.min)) field.min = rec.min;
    if (typeof rec.max === "number" && Number.isFinite(rec.max)) field.max = rec.max;
    if (typeof rec.integer === "boolean") field.integer = rec.integer;
  }
  return field;
}

/**
 * Import a full template JSON package (`field_mappings`, optional `input_fields`, optional `blank_fields`).
 * Never overwrites existing questions, existing field mappings, or existing blank markings.
 */
export function importTemplateConfiguration(
  raw: unknown,
  rows: readonly MappingRow[],
  currentInputs: readonly RewriteDocumentInputField[],
  currentBlanks: readonly string[],
  catalogue: readonly RewriteDocumentCatalogueField[],
  purpose: RewriteDocumentPurpose,
  fileType: RewriteDocumentFileType,
): {
  rows: MappingRow[];
  inputs: RewriteDocumentInputField[];
  blankFields: string[];
  addedMappings: number;
  addedInputs: number;
  addedBlanks: number;
  skippedMappings: number;
} {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) {
    throw new Error("Import a JSON object containing field_mappings.");
  }
  const obj = raw as Record<string, unknown>;
  const existingKeys = new Set(currentInputs.map((f) => f.key));
  const mergedInputs: RewriteDocumentInputField[] = [...currentInputs];
  let addedInputs = 0;

  if (obj.input_fields !== undefined) {
    if (!Array.isArray(obj.input_fields)) {
      throw new Error("input_fields must be a list of question definitions.");
    }
    for (const entry of obj.input_fields) {
      const parsed = parseImportedInputField(entry);
      if (!parsed) {
        throw new Error("The import contains an invalid question in input_fields. Nothing was imported.");
      }
      if (!existingKeys.has(parsed.key) && mergedInputs.length < MAX_INPUT_FIELDS) {
        mergedInputs.push(parsed);
        existingKeys.add(parsed.key);
        addedInputs += 1;
      }
    }
  }

  const nextAllowed = allowedSources(
    mappingOptionGroups(catalogue, purpose, mergedInputs, fileType === "pdf_form"),
  );
  const mappingResult =
    obj.field_mappings !== undefined
      ? importReviewedMappings(obj, rows, nextAllowed)
      : { rows: [...rows], added: 0, skipped: 0 };

  const mappedTargets = new Set(
    mappingResult.rows.filter((row) => !row.unused && row.source !== null).map((row) => row.target),
  );
  const validTargets = new Set(
    mappingResult.rows.filter((row) => !row.unused).map((row) => row.target),
  );
  const blankSet = new Set(currentBlanks.filter((target) => !mappedTargets.has(target)));
  let addedBlanks = 0;

  if (obj.blank_fields !== undefined && fileType === "pdf_form") {
    if (!Array.isArray(obj.blank_fields) || obj.blank_fields.some((b) => typeof b !== "string")) {
      throw new Error("blank_fields must be a list of PDF field names.");
    }
    for (const target of obj.blank_fields as string[]) {
      if (validTargets.has(target) && !mappedTargets.has(target) && !blankSet.has(target)) {
        blankSet.add(target);
        addedBlanks += 1;
      }
    }
  }

  return {
    rows: mappingResult.rows,
    inputs: mergedInputs,
    blankFields: [...blankSet],
    addedMappings: mappingResult.added,
    addedInputs,
    addedBlanks,
    skippedMappings: mappingResult.skipped,
  };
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
  const { options: _options, min: _min, max: _max, integer: _integer, ...base } = field;
  return {
    ...base,
    type,
    entity_type: type === "entity" ? "additional_interest" : null,
    multiple: false,
    sensitive: type === "text" ? field.sensitive : false,
    ...(type === "choice" ? { options: field.options ?? [{ label: "", value: "" }] } : {}),
    ...(type === "number"
      ? {
          ...(field.min !== undefined ? { min: field.min } : {}),
          ...(field.max !== undefined ? { max: field.max } : {}),
          integer: field.integer ?? false,
        }
      : {}),
  };
}

export interface InputFieldProblems {
  key?: string;
  label?: string;
  configuration?: string;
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
    if (
      field.type === "choice" &&
      (!field.options?.length ||
        field.options.some((option) => !option.label.trim() || !option.value.trim()) ||
        new Set(field.options.map((option) => option.value)).size !== field.options.length)
    )
      problems.configuration = "Add choices with distinct PDF values and non-empty labels.";
    if (
      field.type === "number" &&
      field.min !== undefined &&
      field.max !== undefined &&
      field.min > field.max
    )
      problems.configuration = "The maximum must be at least the minimum.";
    return problems;
  });
}

export interface InputFieldGroup {
  /** Normalized trimmed section name, or `""` for unsectioned questions. */
  section: string;
  items: { field: RewriteDocumentInputField; index: number }[];
}

export const normalizeSectionName = (section?: string | null): string => (section ?? "").trim();

/** Group input fields by section in first-appearance order (matches RewriteDocumentInputs). */
export function groupInputFields(
  fields: readonly RewriteDocumentInputField[],
  extraEmptySections: readonly string[] = [],
): InputFieldGroup[] {
  const bySection = new Map<string, { field: RewriteDocumentInputField; index: number }[]>();
  fields.forEach((field, index) => {
    const section = normalizeSectionName(field.section);
    const bucket = bySection.get(section) ?? [];
    bucket.push({ field, index });
    bySection.set(section, bucket);
  });
  for (const raw of extraEmptySections) {
    const section = normalizeSectionName(raw);
    if (section && !bySection.has(section)) bySection.set(section, []);
  }
  return [...bySection.entries()].map(([section, items]) => ({ section, items }));
}

function flattenGroups(groups: readonly InputFieldGroup[]): RewriteDocumentInputField[] {
  return groups.flatMap((group) => group.items.map((item) => item.field));
}

/**
 * Move a single question to a target section and position (within that section) via drag-and-drop.
 * Keeps all sections contiguous so the rendered generation form matches editor order 1-to-1.
 */
export function moveInputFieldToSection(
  fields: readonly RewriteDocumentInputField[],
  fromIndex: number,
  targetSection: string,
  targetPositionInSection?: number,
): RewriteDocumentInputField[] {
  const moving = fields[fromIndex];
  if (!moving) return [...fields];

  const normalizedTarget = normalizeSectionName(targetSection);
  const groups = groupInputFields(fields);
  let sourceGroupIdx = -1;
  let sourcePosInGroup = -1;

  for (let g = 0; g < groups.length; g += 1) {
    const pos = groups[g]!.items.findIndex((item) => item.index === fromIndex);
    if (pos !== -1) {
      sourceGroupIdx = g;
      sourcePosInGroup = pos;
      break;
    }
  }
  if (sourceGroupIdx === -1) return [...fields];

  const updatedField: RewriteDocumentInputField = { ...moving };
  if (normalizedTarget) updatedField.section = normalizedTarget;
  else delete updatedField.section;

  // Remove from original group.
  const sourceGroup = groups[sourceGroupIdx]!;
  sourceGroup.items.splice(sourcePosInGroup, 1);

  let targetGroup = groups.find((group) => group.section === normalizedTarget);
  if (!targetGroup) {
    targetGroup = { section: normalizedTarget, items: [] };
    // Preserve relative position when creating a new section:
    // if it was the first item of its group, place the new section before that group;
    // otherwise place it immediately after that group (never jumping to the very bottom).
    const insertGroupAt = sourcePosInGroup === 0 ? sourceGroupIdx : sourceGroupIdx + 1;
    groups.splice(insertGroupAt, 0, targetGroup);
  }

  let rawInsertAt =
    targetPositionInSection == null ? targetGroup.items.length : targetPositionInSection;

  // If moving down within the exact same section, account for the removed item above it.
  if (
    targetGroup === sourceGroup &&
    targetPositionInSection != null &&
    sourcePosInGroup < targetPositionInSection
  ) {
    rawInsertAt -= 1;
  }

  const insertAt = Math.max(0, Math.min(rawInsertAt, targetGroup.items.length));
  targetGroup.items.splice(insertAt, 0, { field: updatedField, index: fromIndex });
  return flattenGroups(groups.filter((group) => group.items.length > 0));
}

/** Reorder an entire section group before/after another section group. */
export function moveInputSection(
  fields: readonly RewriteDocumentInputField[],
  fromSection: string,
  toSectionIndex: number,
): RewriteDocumentInputField[] {
  const normalizedFrom = normalizeSectionName(fromSection);
  const groups = groupInputFields(fields);
  const currentIdx = groups.findIndex((group) => group.section === normalizedFrom);
  if (currentIdx === -1) return [...fields];
  const clamped = Math.max(0, Math.min(toSectionIndex, groups.length - 1));
  if (currentIdx === clamped) return flattenGroups(groups);
  const [moved] = groups.splice(currentIdx, 1);
  groups.splice(clamped, 0, moved!);
  return flattenGroups(groups);
}

/** Rename all questions in a section in place (merges cleanly if target section already exists). */
export function renameInputSection(
  fields: readonly RewriteDocumentInputField[],
  oldSection: string,
  newSection: string,
): RewriteDocumentInputField[] {
  const from = normalizeSectionName(oldSection);
  const to = normalizeSectionName(newSection);
  if (from === to) return [...fields];
  const groups = groupInputFields(fields);
  const sourceIdx = groups.findIndex((group) => group.section === from);
  if (sourceIdx === -1) return [...fields];

  const renamedItems = groups[sourceIdx]!.items.map(({ field, index }) => {
    const next: RewriteDocumentInputField = { ...field };
    if (to) next.section = to;
    else delete next.section;
    return { field: next, index };
  });

  const existingTarget = groups.find((group, idx) => idx !== sourceIdx && group.section === to);
  if (existingTarget) {
    existingTarget.items.push(...renamedItems);
    groups.splice(sourceIdx, 1);
  } else {
    groups[sourceIdx] = { section: to, items: renamedItems };
  }
  return flattenGroups(groups);
}

export type DocumentFieldKind = "data" | "input" | "blank" | "unassigned";

/** Friendly display title for raw PDF/Word field names like `brokerage_address1` -> `Brokerage Address 1`. */
export function humanizeFieldName(target: string): string {
  const cleaned = target
    .replace(/([a-z])([A-Z])/g, "$1 $2")
    .replace(/([A-Za-z])(\d+)/g, "$1 $2")
    .replace(/[._-]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
  if (!cleaned) return target;
  return cleaned
    .split(" ")
    .map((word) => (word.length <= 3 && word === word.toUpperCase() ? word : word.charAt(0).toUpperCase() + word.slice(1)))
    .join(" ");
}

/** Input paths selectable when binding a document field to an existing user-input question. */
export function existingInputBindingOptions(
  fields: readonly RewriteDocumentInputField[],
): { label: string; path: string; key: string; isContactPart: boolean }[] {
  return fields
    .filter((field) => field.key !== "")
    .flatMap((field): { label: string; path: string; key: string; isContactPart: boolean }[] => {
      const label = field.label.trim() || field.key;
      if (field.type === "entity") {
        return CONTACT_PARTS.map(([part, partLabel]) => ({
          label: `${label} › ${partLabel}`,
          path: `input.${field.key}.${part}`,
          key: field.key,
          isContactPart: true,
        }));
      }
      return [{ label, path: `input.${field.key}`, key: field.key, isContactPart: false }];
    });
}

/** Suggest a brand-new question from a PDF/Word field without touching other questions. */
export function createInputForTarget(
  target: string,
  inputs: readonly RewriteDocumentInputField[],
  metadata?: import("@/services/policyRewriteDocumentsApi").RewritePdfField,
  overrideType?: RewriteDocumentInputType,
): RewriteDocumentInputField {
  const key = suggestInputKey(
    target,
    inputs.map((field) => field.key),
  );
  const options = metadata?.options.filter((option) => option !== "Off") ?? [];
  const choice = !overrideType && (metadata?.radio || metadata?.type === "Choice");
  const type: RewriteDocumentInputType =
    overrideType ?? (choice ? "choice" : metadata?.type === "Button" ? "checkbox" : "text");
  return {
    ...newInputField(),
    key:
      key ||
      suggestInputKey(
        "Answer",
        inputs.map((field) => field.key),
      ),
    label: humanizeFieldName(target),
    type,
    entity_type: type === "entity" ? "additional_interest" : null,
    ...(type === "choice"
      ? {
          options:
            options.length > 0
              ? options.map((value) => ({ label: value, value }))
              : [{ label: "", value: "" }],
        }
      : {}),
  };
}

export function documentFieldKind(
  row: MappingRow,
  blankFields: readonly string[],
): DocumentFieldKind {
  if (row.source?.startsWith("input.")) return "input";
  if (row.source !== null) return "data";
  if (row.pendingData) return "data";
  return blankFields.includes(row.target) ? "blank" : "unassigned";
}

/** Classify once: a new question and its PDF/Word mapping are created together. */
export function assignDocumentField(
  row: MappingRow,
  kind: DocumentFieldKind,
  inputs: readonly RewriteDocumentInputField[],
  metadata?: import("@/services/policyRewriteDocumentsApi").RewritePdfField,
): { row: MappingRow; inputs: RewriteDocumentInputField[] } {
  if (kind === "input" && row.source?.startsWith("input.")) return { row, inputs: [...inputs] };
  const clean = { ...row };
  delete clean.pendingData;
  if (kind !== "input")
    return {
      row: { ...withSource(clean, null), ...(kind === "data" ? { pendingData: true } : {}) },
      inputs: [...inputs],
    };
  const key = suggestInputKey(
    row.target,
    inputs.map((field) => field.key),
  );
  const options = metadata?.options.filter((option) => option !== "Off") ?? [];
  const choice = metadata?.radio || metadata?.type === "Choice";
  const type = choice ? "choice" : metadata?.type === "Button" ? "checkbox" : "text";
  const input: RewriteDocumentInputField = {
    ...newInputField(),
    key:
      key ||
      suggestInputKey(
        "Answer",
        inputs.map((field) => field.key),
      ),
    label: row.target.replace(/_/g, " "),
    type,
    ...(choice ? { options: options.map((value) => ({ label: value, value })) } : {}),
  };
  return { row: withSource(clean, `input.${input.key}`), inputs: [...inputs, input] };
}
