import { isAxiosError } from "axios";
import { api } from "@/services/api";
import { normalizeDefinition } from "./definition";

export type FieldType =
  | "text"
  | "textarea"
  | "number"
  | "currency"
  | "date"
  | "checkbox"
  | "select"
  | "radio"
  | "address"
  | "member"
  | "checkbox_group"
  | "label"
  | "spacer";
export type TableColumnType = "text" | "number" | "currency" | "select";
export type GroupTone = "neutral" | "blue" | "green" | "amber" | "rose" | "violet";
export type GroupKind = "fields" | "table" | "repeat";
export type Province =
  | "AB"
  | "BC"
  | "MB"
  | "NB"
  | "NL"
  | "NS"
  | "NT"
  | "NU"
  | "ON"
  | "PE"
  | "QC"
  | "SK"
  | "YT";
export type SourceEntity = "account" | "member";
export type AddressType = "primary" | "mailing" | "home" | "billing";
/** Checkbox groups answer with the ticked option values; repeating groups list their item IDs. */
export type Answer = string | number | boolean | null | string[];
export type Answers = Record<string, Answer>;
/** One repeating item's output: its field answers keyed by data key. */
export type OutputRecord = Record<string, Answer | Record<string, Answer>>;
export type OutputValue = Answer | Record<string, Answer> | OutputRecord[];
export interface CoverageOption {
  id: string;
  label: string;
  value: string;
}
export interface VisibilityRule {
  field_id: string;
  operator: "equals" | "not_equals" | "truthy" | "falsy" | "contains" | "not_contains";
  value?: string | number | boolean;
}
/** Locks a field to an account or member value; member sources read the member chosen in `picker_field_id`. */
export interface FieldSource {
  entity: SourceEntity;
  attribute: string;
  picker_field_id: string | null;
  address_type: AddressType | null;
}
export interface CoverageField {
  id: string;
  key: string;
  label: string;
  type: FieldType;
  required: boolean;
  checkbox_label_position: "left" | "right";
  radio_layout: "horizontal" | "vertical";
  address_line2: boolean;
  default_province: Province | null;
  member_default: "primary_insured" | "none";
  source: FieldSource | null;
  /** "hidden" keeps the label's space; "hidden_full_width" lets the input use it. */
  label_display: "visible" | "hidden" | "hidden_full_width";
  /** Retained for definitions authored with independent columns. */
  column: 1 | 2;
  cell_span?: 1 | 2 | 3 | 4 | "full";
  new_line?: boolean;
  /** Shown beside number inputs, e.g. "sq ft" or "km". */
  unit: string;
  /** Plain numbers omit grouping separators unless explicitly enabled. */
  use_grouping: boolean;
  options: CoverageOption[];
  show_when?: VisibilityRule;
}
export interface AddressValue {
  address1: string | null;
  address2: string | null;
  city: string | null;
  province: Province | null;
  postal_code: string | null;
}
export interface SourceMember {
  id: number;
  name: string | null;
  first_name: string | null;
  last_name: string | null;
  company_name: string | null;
  date_of_birth: string | null;
  relationship: string | null;
  member_type: string;
  is_primary: boolean;
  phone: string | null;
  email: string | null;
  addresses: Record<AddressType, AddressValue | null>;
}
/** Read-only account and member values that locked fields display. */
export interface SourceContext {
  account: {
    customer_code: string;
    name: string | null;
    phone: string | null;
    email: string | null;
    address: AddressValue;
  };
  members: SourceMember[];
  primary_insured_id: number | null;
}
export interface TableColumn {
  id: string;
  key: string;
  label: string;
  type: TableColumnType;
  use_grouping: boolean;
  options: CoverageOption[];
}
/** An extra input owned by one coverage line, such as an outbuilding's square footage. */
export interface RowInput {
  id: string;
  key: string;
  label: string;
  type: "text" | "number" | "currency";
  unit: string;
  use_grouping: boolean;
}
export interface TableRow {
  id: string;
  type?: "coverage" | "spacer";
  /** Older rows inherit the table's included_column setting. */
  included_checkbox?: boolean;
  key: string;
  label: string;
  required: boolean;
  inputs: RowInput[];
  na_column_ids: string[];
  option_overrides: { column_id: string; options: CoverageOption[] }[];
  show_when?: VisibilityRule;
}
export interface CoverageTable {
  row_header: string;
  included_column: boolean;
  included_label: string;
  /** "left" puts the included checkbox before the coverage name. */
  included_position: "left" | "right";
  columns: TableColumn[];
  rows: TableRow[];
}
export interface RepeatSettings {
  key: string;
  item_label: string;
  min_items: number;
  max_items: number;
  /** "stacked" gives each item its own block; "line" lists each item on one row. */
  layout: "stacked" | "line";
  /** Fields whose answers name an item, e.g. "Vehicle 1 · 2019 Honda Civic". */
  title_field_ids: string[];
}
export interface CoverageGroup {
  id: string;
  title: string;
  column: 1 | 2;
  /** Spans both columns of a two-column section. */
  span: boolean;
  /** Maximum equal-width cells on one line (or the legacy column count). */
  field_columns: 1 | 2 | 3 | 4;
  /** Omitted on definitions authored with independent field columns. */
  field_layout?: "columns" | "rows";
  label_placement?: "beside" | "above";
  tone: GroupTone;
  kind: GroupKind;
  fields: CoverageField[];
  table?: CoverageTable;
  repeat?: RepeatSettings;
}
export interface CoverageSection {
  id: string;
  title: string;
  columns: 1 | 2;
  groups: CoverageGroup[];
}
export interface CoverageDefinition {
  schema_version: 1;
  layout: "compact" | "standard";
  sections: CoverageSection[];
}
export interface ComponentDraft {
  name: string;
  description: string;
  definition: CoverageDefinition;
}
export interface ComponentSummary {
  id: number;
  name: string;
  description: string;
  version: number;
  published_version: number;
  has_unpublished_changes: boolean;
  updated_at: string;
  updated_by: string;
}
export interface PublishedSummary {
  number: number;
  name: string;
  published_at: string;
  published_by: string;
}
export interface PublishReadinessIssue {
  path: string;
  message: string;
  target_id: string | null;
  target_label: string | null;
}
export interface PublishReadiness {
  ready: boolean;
  issues: PublishReadinessIssue[];
}
export interface PublishedComponent extends PublishedSummary, ComponentDraft {}
export interface RewriteComponent extends ComponentSummary, ComponentDraft {
  versions: PublishedSummary[];
}
interface Envelope<T> {
  success: true;
  data: T;
}
const base = "/coverage-builder-rewrite/components";
const normalized = <T extends ComponentDraft>(component: T): T => {
  if (Array.isArray(component?.definition?.sections)) normalizeDefinition(component.definition);
  return component;
};
export const coverageBuilderApi = {
  async list() {
    return (await api.get<Envelope<ComponentSummary[]>>(base)).data.data;
  },
  async get(id: number) {
    return normalized((await api.get<Envelope<RewriteComponent>>(`${base}/${id}`)).data.data);
  },
  async create(draft: ComponentDraft) {
    return normalized((await api.post<Envelope<RewriteComponent>>(base, draft)).data.data);
  },
  async save(id: number, version: number, draft: ComponentDraft) {
    return normalized(
      (await api.put<Envelope<RewriteComponent>>(`${base}/${id}`, { ...draft, version })).data.data,
    );
  },
  async publishReadiness(id: number, version: number) {
    return (
      await api.post<Envelope<PublishReadiness>>(`${base}/${id}/publish-readiness`, { version })
    ).data.data;
  },
  async publish(id: number, version: number) {
    return normalized(
      (await api.post<Envelope<RewriteComponent>>(`${base}/${id}/publish`, { version })).data.data,
    );
  },
  async published(id: number, number: number) {
    return normalized(
      (await api.get<Envelope<PublishedComponent>>(`${base}/${id}/versions/${number}`)).data.data,
    );
  },
  async sourceContext(customerCode: string) {
    return (
      await api.get<Envelope<SourceContext>>(
        `/coverage-builder-rewrite/source-context/${encodeURIComponent(customerCode)}`,
      )
    ).data.data;
  },
};

export function builderError(error: unknown): string {
  if (isAxiosError(error)) {
    const body = error.response?.data;
    if (body && typeof body === "object") {
      return (
        [body.message ?? body.error, body.details && JSON.stringify(body.details)]
          .filter(Boolean)
          .join(" — ") || error.message
      );
    }
    return error.message;
  }
  if (error && typeof error === "object" && "message" in error && typeof error.message === "string")
    return error.message;
  return "Could not complete the request. Your unsaved changes have been kept.";
}
