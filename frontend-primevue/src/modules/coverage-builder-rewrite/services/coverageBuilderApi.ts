import { isAxiosError } from "axios";
import { api } from "@/services/api";

export type FieldType =
  | "text"
  | "textarea"
  | "number"
  | "currency"
  | "date"
  | "checkbox"
  | "select";
export type Answer = string | number | boolean | null;
export type Answers = Record<string, Answer>;
export interface CoverageField {
  id: string;
  key: string;
  label: string;
  type: FieldType;
  required: boolean;
  checkbox_label_position: "left" | "right";
  options: { id: string; label: string; value: string }[];
  show_when?: {
    field_id: string;
    operator: "equals" | "not_equals" | "truthy" | "falsy";
    value?: string | number | boolean;
  };
}
export interface CoverageGroup {
  id: string;
  title: string;
  column: 1 | 2;
  fields: CoverageField[];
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
export const coverageBuilderApi = {
  async list() {
    return (await api.get<Envelope<ComponentSummary[]>>(base)).data.data;
  },
  async get(id: number) {
    return (await api.get<Envelope<RewriteComponent>>(`${base}/${id}`)).data.data;
  },
  async create(draft: ComponentDraft) {
    return (await api.post<Envelope<RewriteComponent>>(base, draft)).data.data;
  },
  async save(id: number, version: number, draft: ComponentDraft) {
    return (await api.put<Envelope<RewriteComponent>>(`${base}/${id}`, { ...draft, version })).data
      .data;
  },
  async publish(id: number, version: number) {
    return (await api.post<Envelope<RewriteComponent>>(`${base}/${id}/publish`, { version })).data
      .data;
  },
  async published(id: number, number: number) {
    return (await api.get<Envelope<PublishedComponent>>(`${base}/${id}/versions/${number}`)).data
      .data;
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
