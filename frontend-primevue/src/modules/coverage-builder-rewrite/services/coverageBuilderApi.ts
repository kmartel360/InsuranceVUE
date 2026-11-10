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
  | "member";
export type TableColumnType = "text" | "number" | "currency" | "select";
export type GroupTone = "neutral" | "blue" | "green" | "amber" | "rose" | "violet";
export type GroupKind = "fields" | "table";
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
export type Answer = string | number | boolean | null;
export type Answers = Record<string, Answer>;
export type OutputValue = Answer | Record<string, Answer>;
export interface CoverageOption {
  id: string;
  label: string;
  value: string;
}
export interface VisibilityRule {
  field_id: string;
  operator: "equals" | "not_equals" | "truthy" | "falsy";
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
  options: CoverageOption[];
}
export interface TableRow {
  id: string;
  key: string;
  label: string;
  required: boolean;
  na_column_ids: string[];
  option_overrides: { column_id: string; options: CoverageOption[] }[];
  show_when?: VisibilityRule;
}
export interface CoverageTable {
  row_header: string;
  included_column: boolean;
  included_label: string;
  columns: TableColumn[];
  rows: TableRow[];
}
export interface CoverageGroup {
  id: string;
  title: string;
  column: 1 | 2;
  tone: GroupTone;
  kind: GroupKind;
  fields: CoverageField[];
  table?: CoverageTable;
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
