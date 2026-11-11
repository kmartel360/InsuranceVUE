import { api } from "@/services/api";
import { builderError, type PublishedSummary } from "./coverageBuilderApi";
import { failureBody, type PageKind } from "./pagesApi";
import type { VisibilityRule } from "./coverageBuilderApi";

export interface FormVisibilityRule extends VisibilityRule {
  page_placement_id: string;
  component_placement_id: string;
}

export interface FormPlacement {
  id: string;
  key: string;
  page_id: number;
  version: number;
  scope?: "policy" | "location";
  show_when?: FormVisibilityRule;
}
export interface FormDefinition {
  schema_version: 1;
  /** Regular pages: always part of the form, in this order. */
  pages: FormPlacement[];
  /** Specialty pages the form offers; staff add them to a policy when they apply. */
  specialty_pages: FormPlacement[];
}
export interface FormDraft {
  name: string;
  description: string;
  definition: FormDefinition;
}
export interface ResolvedPageComponent {
  component_id: number;
  name: string;
  version: number;
}
/** A pinned page version, without its component definitions (read those from the page version). */
export interface ResolvedPage {
  placement_id: string;
  page_id: number;
  name: string;
  kind: PageKind;
  version: number;
  latest_version: number;
  update_available: boolean;
  components: ResolvedPageComponent[];
}
export interface FormSummary {
  id: number;
  name: string;
  description: string;
  version: number;
  published_version: number;
  has_unpublished_changes: boolean;
  page_count: number;
  specialty_count: number;
  updated_at: string;
  updated_by: string;
  versions: PublishedSummary[];
}
/** A placement identity frozen by any published version; its key and page can never change. */
export interface PublishedFormPlacement {
  id: string;
  key: string;
  page_id: number;
  scope?: "policy" | "location";
}
export interface RewriteForm extends FormSummary, FormDraft {
  pages: ResolvedPage[];
  published_placements: PublishedFormPlacement[];
}
export interface PublishedForm extends PublishedSummary, FormDraft {
  pages: ResolvedPage[];
}
interface Envelope<T> {
  success: true;
  data: T;
}
const base = "/coverage-builder-rewrite/forms";
export const formsApi = {
  async list() {
    return (await api.get<Envelope<FormSummary[]>>(base)).data.data;
  },
  async get(id: number) {
    return (await api.get<Envelope<RewriteForm>>(`${base}/${id}`)).data.data;
  },
  async create(draft: FormDraft) {
    return (await api.post<Envelope<RewriteForm>>(base, draft)).data.data;
  },
  async save(id: number, version: number, draft: FormDraft) {
    return (await api.put<Envelope<RewriteForm>>(`${base}/${id}`, { ...draft, version })).data.data;
  },
  async publish(id: number, version: number) {
    return (await api.post<Envelope<RewriteForm>>(`${base}/${id}/publish`, { version })).data.data;
  },
  async published(id: number, number: number) {
    return (await api.get<Envelope<PublishedForm>>(`${base}/${id}/versions/${number}`)).data.data;
  },
};

export interface FormFailure {
  message: string;
  /** Messages the API attached to individual form pages, keyed by placement id. */
  placements: Record<string, string>;
}
const strings = (value: unknown): string[] =>
  Array.isArray(value) && value.every((item): item is string => typeof item === "string")
    ? value
    : [];
/** Turns an API failure into one message plus per-page messages, never raw JSON ids. */
export function formFailure(error: unknown, placementIds: Iterable<string>): FormFailure {
  const body = failureBody(error);
  const message = typeof body?.message === "string" ? body.message : undefined;
  const details: unknown = body?.details;
  if (details && typeof details === "object" && !Array.isArray(details)) {
    const record = details as Record<string, unknown>;
    const known = new Set(placementIds);
    const placements = Object.fromEntries(
      Object.entries(record).filter(
        (entry): entry is [string, string] => known.has(entry[0]) && typeof entry[1] === "string",
      ),
    );
    if (Object.keys(placements).length)
      return {
        message: `${message ?? "Some pages need attention."} See the highlighted pages.`,
        placements,
      };
    if (typeof record.current_version === "number")
      return {
        message:
          "This form changed after you opened it. Choose Reload saved, then re-apply your edits.",
        placements: {},
      };
    const definition = record.definition;
    if (definition && typeof definition === "object") {
      const lists = definition as Record<string, unknown>;
      const messages = [...strings(lists.pages), ...strings(lists.specialty_pages)];
      if (messages.length) return { message: messages.join(" "), placements: {} };
    }
  }
  return { message: builderError(error), placements: {} };
}
