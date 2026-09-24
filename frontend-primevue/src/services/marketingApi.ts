import { api } from "@/services/api";
import type { AxiosResponse } from "axios";

// ─── Types ────────────────────────────────────────────────────────────────────

export interface SegmentRule {
  field:
    | "customer_type"
    | "province"
    | "active"
    | "expiry_days"
    | "policy_status"
    | "lob_id"
    | "is_prospect"
    | "lifecycle_status"
    | "prospect_stage"
    | "source";
  op: "eq" | "neq" | "lte" | "gte" | "in";
  value: string | number | boolean | string[] | number[];
}

export interface SegmentFilters {
  rules: SegmentRule[];
}

export interface MarketingSegment {
  id: number;
  name: string;
  description: string | null;
  filters: SegmentFilters;
  is_system: boolean;
  client_count?: number | null;
  created_at: string;
  updated_at: string;
}

export interface MarketingCampaign {
  id: number;
  name: string;
  segment_id: number | null;
  segment_name: string | null;
  email_template_id: number | null;
  template_name: string | null;
  subject_override: string | null;
  status: "draft" | "sending" | "sent" | "cancelled";
  scheduled_at: string | null;
  sent_at: string | null;
  total_recipients: number;
  total_sent: number;
  total_failed: number;
  created_at: string;
  updated_at: string;
}

export interface MarketingEmailSend {
  id: number;
  campaign_id: number | null;
  automation_id: number | null;
  client_customer_code: string | null;
  client_name: string | null;
  email_address: string;
  subject: string;
  body: string | null;
  status: "pending" | "sent" | "failed";
  error_message: string | null;
  sent_at: string | null;
  sent_by: string | null;
  created_at: string;
  // Present only on /marketing/queue results
  source?: "campaign" | "automation";
  source_name?: string | null;
}

export type AutomationTrigger =
  | "renewal_reminder"
  | "win_back"
  | "welcome"
  | "birthday"
  | "prospect_x_date"
  | "custom";

export interface MarketingAutomation {
  id: number;
  name: string;
  trigger_type: AutomationTrigger;
  config: Record<string, unknown>;
  email_template_id: number | null;
  template_name: string | null;
  segment_id: number | null;
  segment_name: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface MarketingDashboard {
  total_segments: number;
  total_campaigns: number;
  sent_campaigns: number;
  active_automations: number;
  emails_last_30_days: number;
  pending_queue: number;
  recent_campaigns: MarketingCampaign[];
  renewals_next_7_days: number;
}

export interface SegmentPreview {
  total: number;
  preview: Array<{
    customer_code: string;
    display_name: string;
    email_count: number;
    primary_email: string | null;
  }>;
}

export interface CampaignSendResult {
  queued: number;
  total: number;
}

export interface PaginatedResult<T> {
  data: T[];
  total: number;
  page: number;
  pages: number;
}

// ─── Segments ─────────────────────────────────────────────────────────────────

export const segmentsApi = {
  list(): Promise<MarketingSegment[]> {
    return api.get("/marketing/segments").then((r: AxiosResponse) => r.data.data);
  },
  get(id: number): Promise<MarketingSegment> {
    return api.get(`/marketing/segments/${id}`).then((r: AxiosResponse) => r.data.data);
  },
  create(payload: {
    name: string;
    description?: string;
    filters?: SegmentFilters;
  }): Promise<MarketingSegment> {
    return api.post("/marketing/segments", payload).then((r: AxiosResponse) => r.data.data);
  },
  update(
    id: number,
    payload: Partial<{ name: string; description: string; filters: SegmentFilters }>,
  ): Promise<MarketingSegment> {
    return api
      .put(`/marketing/segments/${id}`, payload)
      .then((r: AxiosResponse) => r.data.data);
  },
  delete(id: number): Promise<void> {
    return api.delete(`/marketing/segments/${id}`);
  },
  preview(id: number): Promise<SegmentPreview> {
    return api.get(`/marketing/segments/${id}/preview`).then((r: AxiosResponse) => r.data.data);
  },
};

// ─── Campaigns ────────────────────────────────────────────────────────────────

export const campaignsApi = {
  list(page = 1, perPage = 25): Promise<PaginatedResult<MarketingCampaign>> {
    return api
      .get("/marketing/campaigns", { params: { page, per_page: perPage } })
      .then((r: AxiosResponse) => r.data);
  },
  get(id: number): Promise<MarketingCampaign> {
    return api.get(`/marketing/campaigns/${id}`).then((r: AxiosResponse) => r.data.data);
  },
  create(payload: {
    name: string;
    segment_id?: number | null;
    email_template_id?: number | null;
    subject_override?: string | null;
  }): Promise<MarketingCampaign> {
    return api.post("/marketing/campaigns", payload).then((r: AxiosResponse) => r.data.data);
  },
  update(
    id: number,
    payload: Partial<{
      name: string;
      segment_id: number | null;
      email_template_id: number | null;
      subject_override: string | null;
    }>,
  ): Promise<MarketingCampaign> {
    return api
      .put(`/marketing/campaigns/${id}`, payload)
      .then((r: AxiosResponse) => r.data.data);
  },
  delete(id: number): Promise<void> {
    return api.delete(`/marketing/campaigns/${id}`);
  },
  send(id: number): Promise<CampaignSendResult> {
    return api.post(`/marketing/campaigns/${id}/send`).then((r: AxiosResponse) => r.data.data);
  },
  getSends(
    id: number,
    page = 1,
    perPage = 50,
  ): Promise<{ data: MarketingEmailSend[]; total: number }> {
    return api
      .get(`/marketing/campaigns/${id}/sends`, { params: { page, per_page: perPage } })
      .then((r: AxiosResponse) => r.data);
  },
};

// ─── Automations ──────────────────────────────────────────────────────────────

export const automationsApi = {
  list(): Promise<MarketingAutomation[]> {
    return api.get("/marketing/automations").then((r: AxiosResponse) => r.data.data);
  },
  get(id: number): Promise<MarketingAutomation> {
    return api.get(`/marketing/automations/${id}`).then((r: AxiosResponse) => r.data.data);
  },
  create(payload: {
    name: string;
    trigger_type: AutomationTrigger;
    config?: Record<string, unknown>;
    email_template_id?: number | null;
    segment_id?: number | null;
    is_active?: boolean;
  }): Promise<MarketingAutomation> {
    return api.post("/marketing/automations", payload).then((r: AxiosResponse) => r.data.data);
  },
  update(
    id: number,
    payload: Partial<{
      name: string;
      trigger_type: AutomationTrigger;
      config: Record<string, unknown>;
      email_template_id: number | null;
      segment_id: number | null;
      is_active: boolean;
    }>,
  ): Promise<MarketingAutomation> {
    return api
      .put(`/marketing/automations/${id}`, payload)
      .then((r: AxiosResponse) => r.data.data);
  },
  delete(id: number): Promise<void> {
    return api.delete(`/marketing/automations/${id}`);
  },
  toggle(id: number): Promise<{ is_active: boolean }> {
    return api
      .post(`/marketing/automations/${id}/toggle`)
      .then((r: AxiosResponse) => r.data.data);
  },
  runDaily(): Promise<{ queued: number; skipped: number }> {
    return api.post("/marketing/automations/run-daily").then((r: AxiosResponse) => r.data.data);
  },
};

// ─── Send Queue ───────────────────────────────────────────────────────────────

export const queueApi = {
  /** List queued (or sent) emails across all campaigns + automations. */
  list(
    status: "pending" | "sent" = "pending",
    page = 1,
    perPage = 50,
  ): Promise<PaginatedResult<MarketingEmailSend>> {
    return api
      .get("/marketing/queue", { params: { status, page, per_page: perPage } })
      .then((r: AxiosResponse) => r.data);
  },
  /** Mark a queued row as sent (or back to pending) after copying it into a mail client. */
  markSent(sendId: number, sent: boolean): Promise<MarketingEmailSend> {
    return api
      .patch(`/marketing/sends/${sendId}`, { sent })
      .then((r: AxiosResponse) => r.data.data);
  },
};

// ─── Dashboard ────────────────────────────────────────────────────────────────

export const marketingDashboardApi = {
  get(): Promise<MarketingDashboard> {
    return api.get("/marketing/dashboard").then((r: AxiosResponse) => r.data.data);
  },
};

// ─── Document Templates (for mail merge picker) ───────────────────────────────

export interface DocumentTemplateOption {
  id: number;
  name: string;
  template_filename: string;
}

export const letterTemplatesApi = {
  list(): Promise<DocumentTemplateOption[]> {
    return api
      .get("/document-templates", { params: { is_active: true, per_page: 200 } })
      .then((r: AxiosResponse) => r.data.data ?? r.data);
  },
};

// ─── Mail Merge Export ────────────────────────────────────────────────────────

export const mailMergeApi = {
  /**
   * Export a ZIP of mail-merge .docx files for all clients in the campaign's segment.
   * Returns a Blob that can be downloaded by the browser.
   */
  export(campaignId: number, templateId: number): Promise<Blob> {
    return api
      .post(
        `/marketing/campaigns/${campaignId}/export-mail-merge`,
        { template_id: templateId },
        { responseType: "blob" },
      )
      .then((r: AxiosResponse) => r.data as Blob);
  },
};
