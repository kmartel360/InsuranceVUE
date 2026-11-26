import type { components } from "@/api/generated/schema";
import { api } from "@/services/api";

type ApiSchemas = components["schemas"];

// ─── Types ───────────────────────────────────────────────────────────────────

export type ActivityType = ApiSchemas["ActivityResponse"]["activity_type"];
export type ActivityStatus = ApiSchemas["ActivityResponse"]["status"];
export type ActivityPriority = ApiSchemas["ActivityResponse"]["priority"];
export type ActivityResponse = ApiSchemas["ActivityResponse"];
export type ActivityStatistics = ApiSchemas["ActivityStatisticsResponse"];
export type ActivityBulkCloseResult = ApiSchemas["ActivityBulkCloseResponse"];
export type ActivityBulkOpenResult = ApiSchemas["ActivityBulkOpenResponse"];

export interface ClientActivity {
  id: number;
  activity_type: ActivityType;
  client_customer_code: string | null;
  client_name?: string | null;
  google_event_id?: string | null;
  title: string;
  description?: string | null;
  status: ActivityStatus;
  priority: ActivityPriority;
  follow_up_date?: string | null;
  related_policy_id?: number | null;
  related_policy_number?: string | null;
  related_document_id?: number | null;
  related_document_name?: string | null;
  related_document_category?: string | null;
  source: "manual" | "system";
  metadata?: Record<string, unknown>;
  notes?: string | null;
  created_at: string;
  created_by?: string | null;
  created_by_username?: string | null;
  closed_by_username?: string | null;
  closed_at?: string | null;
  updated_at?: string | null;
}

export interface ActivitiesPage {
  data: ClientActivity[];
  total: number;
  page: number;
  per_page: number;
  pages: number;
  pagination?: ApiSchemas["ActivityPaginationMeta"];
}

export interface ActivityListParams {
  page?: number;
  limit?: number;
  sort?: string;
  order?: "asc" | "desc";
  include?: string;
  "filter[status_eq]"?: string;
  "filter[priority_eq]"?: string;
  "filter[activity_type_eq]"?: string;
  "filter[client_customer_code_eq]"?: string;
  "filter[title_icontains]"?: string;
  [key: string]: unknown;
}

export interface CreateActivityPayload {
  activity_type: ActivityType;
  title: string;
  client_customer_code?: string | null;
  description?: string | null;
  status?: ActivityStatus;
  priority?: ActivityPriority;
  follow_up_date?: string | null;
  related_policy_id?: number | null;
  related_document_id?: number | null;
  sync_to_google?: boolean;
}

export interface UpdateActivityPayload {
  title?: string;
  client_customer_code?: string | null;
  description?: string | null;
  status?: ActivityStatus;
  priority?: ActivityPriority;
  follow_up_date?: string | null;
  related_policy_id?: number | null;
  related_document_id?: number | null;
  notes?: string | null;
  sync_to_google?: boolean;
}

// ─── API calls ───────────────────────────────────────────────────────────────

export const activitiesApi = {
  list(params: ActivityListParams = {}): Promise<ActivitiesPage> {
    return api.get("/activities", { params }).then((r) => {
      const d = r.data;
      // Handle both paginated `{ data: [], total: N }` and flat arrays
      if (d && Array.isArray(d.data)) return d as ActivitiesPage;
      if (Array.isArray(d))
        return { data: d, total: d.length, page: 1, per_page: d.length, pages: 1 };
      return { data: [], total: 0, page: 1, per_page: 25, pages: 0 };
    });
  },

  get(id: number): Promise<ClientActivity> {
    return api.get(`/activities/${id}`).then((r) => r.data);
  },

  create(payload: CreateActivityPayload): Promise<ClientActivity> {
    return api.post("/activities", payload).then((r) => r.data);
  },

  update(id: number, payload: UpdateActivityPayload): Promise<ClientActivity> {
    return api.put(`/activities/${id}`, payload).then((r) => r.data);
  },

  delete(id: number): Promise<void> {
    return api.delete(`/activities/${id}`).then(() => undefined);
  },

  markComplete(id: number): Promise<ClientActivity> {
    return api.put(`/activities/${id}`, { status: "closed" }).then((r) => r.data);
  },

  reopen(id: number): Promise<ClientActivity> {
    return api.put(`/activities/${id}`, { status: "open" }).then((r) => r.data);
  },

  listByClient(customerCode: string, params: ActivityListParams = {}): Promise<ClientActivity[]> {
    return api
      .get(`/accounts/${customerCode}/activities`, { params })
      .then((r) => (Array.isArray(r.data) ? r.data : (r.data?.data ?? [])));
  },

  listByPolicy(policyId: number, params: ActivityListParams = {}): Promise<ClientActivity[]> {
    return api
      .get(`/policies/${policyId}/activities`, { params })
      .then((r) => (Array.isArray(r.data) ? r.data : (r.data?.data ?? [])));
  },
};
