import { api } from "@/services/api";

// ─── Model interfaces ─────────────────────────────────────────────────────────

export interface CommercialApp {
  id: number;
  client_customer_code: string;
  policy_id: number | null;
  application_type: string;
  application_type_id: number | null;
  template_id: number | null;
  enabled_components: string[] | null;
  enabled_coverages: string[] | null;
  status: "draft" | "completed" | "submitted" | "bound";
  generated_document_id: number | null;
  created_by: string | null;
  created_at: string;
  updated_at: string;
  submitted_at: string | null;
}

export interface CommercialAppDetail extends CommercialApp {
  form_data: Record<string, any>;
  document?: GeneratedDocument;
}

export interface GeneratedDocument {
  id: number;
  filename: string;
  file_path: string;
  mime_type: string;
}

// ─── List response envelopes ──────────────────────────────────────────────────

interface ListResponse {
  data: CommercialApp[];
  total: number;
  limit: number;
  offset: number;
}

interface ClientListResponse {
  data: CommercialApp[];
  total: number;
}

// ─── Request payloads ─────────────────────────────────────────────────────────

export interface CreateCommercialAppPayload {
  client_customer_code: string;
  application_type_id: number;
  policy_id?: number;
  form_data?: Record<string, any>;
  created_by?: string;
  status?: "draft";
}

export interface UpdateCommercialAppPayload {
  form_data?: Record<string, any>;
  form_data_mode?: "merge" | "replace";
  status?: "draft" | "completed" | "submitted" | "bound";
  application_type_id?: number;
}

export interface BindCommercialAppPayload {
  insurance_company_id?: number;
  line_of_business_id?: number;
  commission_agreement_id?: number;
  billing_type?: string;
  premium?: number | null;
  start_date?: string;
  expiry_date?: string;
  transaction_date?: string;
  statement_month?: string;
  notes?: string;
  named_insured_ids?: number[];
}

// ─── API functions ────────────────────────────────────────────────────────────

export const commercialApplicationsApi = {
  /** List all commercial applications with optional filters. */
  list(
    params: {
      client_code?: string;
      status?: string;
      application_type?: string;
      limit?: number;
      offset?: number;
    } = {},
  ) {
    return api.get<ListResponse>("/commercial-applications", { params });
  },

  /** Get all commercial applications for a specific client. */
  listByClient(clientCode: string) {
    return api.get<ClientListResponse>(`/accounts/${clientCode}/commercial-applications`);
  },

  /** Get the application linked to a quote Policy (1:1), or null if none exists yet. */
  getByPolicy(policyId: number) {
    return api
      .get<{ success: boolean; data: CommercialAppDetail | null }>(
        `/policies/${policyId}/commercial-application`,
      )
      .then((r) => r.data.data);
  },

  /** Convert a commercial quote Policy into an active issued policy. */
  bind(policyId: number, payload: BindCommercialAppPayload) {
    return api
      .post<{ success: boolean; data: CommercialAppDetail }>(
        `/policies/${policyId}/commercial-application/bind`,
        payload,
      )
      .then((r) => r.data.data);
  },

  /** Get a single application with form_data. Pass includeDocument=true to embed document metadata. */
  get(id: number, includeDocument = false) {
    return api.get<CommercialAppDetail>(`/commercial-applications/${id}`, {
      params: includeDocument ? { include_document: "true" } : {},
    });
  },

  /** Create a new application. Returns 201 with full form_data. */
  create(payload: CreateCommercialAppPayload) {
    return api.post<CommercialAppDetail>("/commercial-applications", payload);
  },

  /** Save form_data and/or update status. form_data is deep-merged server-side. */
  update(id: number, payload: UpdateCommercialAppPayload) {
    return api.put<CommercialAppDetail>(`/commercial-applications/${id}`, payload);
  },

  /** Permanently delete an application. Backend only allows deletion of status==='draft'. */
  del(id: number) {
    return api.delete(`/commercial-applications/${id}`);
  },

  /** Duplicate an existing application into a new draft copy. */
  duplicate(id: number, createdBy?: string) {
    return api.post<CommercialAppDetail>(`/commercial-applications/${id}/duplicate`, {
      created_by: createdBy,
    });
  },

  /** Generate the filled Word document from the current form_data. */
  generate(id: number, uploadedBy?: string) {
    return api.post<{
      success: boolean;
      document: GeneratedDocument;
      document_path: string;
      message: string;
    }>(`/commercial-applications/${id}/generate`, { uploaded_by: uploadedBy });
  },

  /** Download the generated Word document as a binary blob. */
  download(id: number) {
    return api.get<Blob>(`/commercial-applications/${id}/download`, { responseType: "blob" });
  },
};
