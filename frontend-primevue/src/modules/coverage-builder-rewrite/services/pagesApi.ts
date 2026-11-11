import { isAxiosError } from "axios";
import { api } from "@/services/api";
import { builderError, type CoverageDefinition, type PublishedSummary } from "./coverageBuilderApi";
import { normalizeDefinition } from "./definition";

export type PageKind = "standard" | "specialty";
export interface PagePlacement {
  id: string;
  key: string;
  component_id: number;
  version: number;
}
export interface PageDefinition {
  schema_version: 1;
  components: PagePlacement[];
}
export interface PageDraft {
  name: string;
  description: string;
  kind: PageKind;
  definition: PageDefinition;
}
export interface ResolvedComponent {
  placement_id: string;
  component_id: number;
  name: string;
  version: number;
  latest_version: number;
  update_available: boolean;
  definition: CoverageDefinition;
}
export interface PageSummary {
  id: number;
  name: string;
  description: string;
  kind: PageKind;
  version: number;
  published_version: number;
  has_unpublished_changes: boolean;
  placement_count: number;
  updated_at: string;
  updated_by: string;
  versions: PublishedSummary[];
}
/** A placement identity frozen by any published version; its key can never be reused. */
export interface PublishedPlacement {
  id: string;
  key: string;
  component_id: number;
}
export interface RewritePage extends PageSummary, PageDraft {
  components: ResolvedComponent[];
  published_placements: PublishedPlacement[];
}
export interface PublishedPage extends PublishedSummary, PageDraft {
  components: ResolvedComponent[];
}
interface Envelope<T> {
  success: true;
  data: T;
}
const base = "/coverage-builder-rewrite/pages";
const normalized = <T extends { components?: ResolvedComponent[] }>(page: T): T => {
  for (const component of page?.components ?? [])
    if (Array.isArray(component?.definition?.sections)) normalizeDefinition(component.definition);
  return page;
};
export const pagesApi = {
  async list() {
    return (await api.get<Envelope<PageSummary[]>>(base)).data.data;
  },
  async get(id: number) {
    return normalized((await api.get<Envelope<RewritePage>>(`${base}/${id}`)).data.data);
  },
  async create(draft: PageDraft) {
    return normalized((await api.post<Envelope<RewritePage>>(base, draft)).data.data);
  },
  async save(id: number, version: number, draft: PageDraft) {
    return normalized(
      (await api.put<Envelope<RewritePage>>(`${base}/${id}`, { ...draft, version })).data.data,
    );
  },
  async publish(id: number, version: number) {
    return normalized(
      (await api.post<Envelope<RewritePage>>(`${base}/${id}/publish`, { version })).data.data,
    );
  },
  async published(id: number, number: number) {
    return normalized(
      (await api.get<Envelope<PublishedPage>>(`${base}/${id}/versions/${number}`)).data.data,
    );
  },
};

export interface PageFailure {
  message: string;
  /** Messages the API attached to individual placements, keyed by placement id. */
  placements: Record<string, string>;
}
/** The shared Axios interceptor rejects every 409 with the response body and a type, not the AxiosError. */
export function failureBody(error: unknown): Record<string, unknown> | undefined {
  const body: unknown = isAxiosError(error)
    ? error.response?.data
    : error && typeof error === "object" && "type" in error && error.type === "VERSION_CONFLICT"
      ? error
      : undefined;
  return body && typeof body === "object" && !Array.isArray(body)
    ? (body as Record<string, unknown>)
    : undefined;
}
/** Turns an API failure into one message plus per-placement messages, never raw JSON ids. */
export function pageFailure(error: unknown, placementIds: Iterable<string>): PageFailure {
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
        message: `${message ?? "Some components need attention."} See the highlighted components.`,
        placements,
      };
    if (typeof record.current_version === "number")
      return {
        message:
          "This page changed after you opened it. Choose Reload saved, then re-apply your edits.",
        placements: {},
      };
    if (typeof record.kind === "string" && message !== undefined)
      return { message, placements: {} };
    const definition = record.definition;
    const components =
      definition && typeof definition === "object"
        ? (definition as Record<string, unknown>).components
        : undefined;
    if (Array.isArray(components) && components.every((item) => typeof item === "string"))
      return { message: components.join(" "), placements: {} };
  }
  return { message: builderError(error), placements: {} };
}
