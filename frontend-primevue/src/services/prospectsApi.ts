import { api } from "@/services/api";

// ─── Types ────────────────────────────────────────────────────────────────────

export type ProspectStatus = "new" | "contacted" | "quoted" | "won" | "lost";
export type ProspectSource = "referral" | "cold_call" | "web" | "walk_in" | "other";
export type CustomerType = "personal" | "commercial";
export type QuoteLob = "home" | "auto" | "commercial" | "life" | "other";
export type QuoteStatus = "draft" | "presented" | "accepted" | "declined" | "expired";

export interface ProspectQuote {
  id: number;
  prospect_id: number;
  lob: QuoteLob;
  x_date: string | null;
  current_insurer: string | null;
  current_premium: number | null;
  quoted_premium: number | null;
  quote_date: string | null;
  quote_valid_until: string | null;
  status: QuoteStatus;
  notes: string | null;
  /** LOB-specific rating fields (home/auto details) */
  lob_data: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export type ProspectQuoteInput = Omit<ProspectQuote, "id" | "prospect_id" | "created_at" | "updated_at">;

/** Flat record returned by GET /prospects/x-dates */
export interface XDateRecord extends ProspectQuote {
  /** Next upcoming annual occurrence of the stored x_date */
  x_date: string;
  /** The raw x_date as stored on the quote (may be a prior year) */
  original_x_date: string | null;
  days_remaining: number | null;
  /** True when x_date is in the past (within the 14-day grace window) */
  overdue: boolean;
  prospect: {
    id: number;
    display_name: string;
    status: ProspectStatus;
    do_not_solicit: boolean;
    emails: Array<{ type: string; email: string }>;
    phones: Array<{ type: string; number: string }>;
  };
}

export interface Prospect {
  id: number;
  brokerage_id: number | null;
  branch_id: number | null;
  assigned_user_id: number | null;
  assigned_user_name: string | null;
  customer_type: CustomerType;
  first_name: string | null;
  last_name: string | null;
  company_name: string | null;
  display_name: string;
  phones: Array<{ type: string; number: string }>;
  emails: Array<{ type: string; email: string }>;
  address: string | null;
  city: string | null;
  province: string | null;
  postal_code: string | null;
  source: ProspectSource | null;
  status: ProspectStatus;
  lines_of_business_interest: number[];
  estimated_annual_premium: number | null;
  do_not_solicit: boolean;
  notes: string | null;
  follow_up_date: string | null;
  converted_at: string | null;
  converted_client_code: string | null;
  created_at: string;
  updated_at: string;
  quotes: ProspectQuote[];
}

export interface ProspectInput {
  customer_type?: CustomerType;
  status?: ProspectStatus;
  source?: ProspectSource | null;
  first_name?: string | null;
  last_name?: string | null;
  company_name?: string | null;
  phones?: Array<{ type: string; number: string }>;
  emails?: Array<{ type: string; email: string }>;
  address?: string | null;
  city?: string | null;
  province?: string | null;
  postal_code?: string | null;
  estimated_annual_premium?: number | null;
  do_not_solicit?: boolean;
  notes?: string | null;
  follow_up_date?: string | null;
  lines_of_business_interest?: number[];
  brokerage_id?: number | null;
  branch_id?: number | null;
  assigned_user_id?: number | null;
}

export interface ProspectsListResponse {
  success: boolean;
  data: Prospect[];
  meta?: {
    page: number;
    per_page: number;
    total: number;
    pages: number;
  };
}

// ─── API ──────────────────────────────────────────────────────────────────────

export const prospectsApi = {
  list(
    params: {
      status?: ProspectStatus;
      assigned_user_id?: number;
      brokerage_id?: number;
      branch_id?: number;
      search?: string;
      page?: number;
      per_page?: number;
    } = {},
  ): Promise<ProspectsListResponse> {
    return api.get<ProspectsListResponse>("/prospects", { params }).then((r) => r.data);
  },

  get(id: number): Promise<Prospect> {
    return api
      .get<{ success: boolean; data: Prospect }>(`/prospects/${id}`)
      .then((r) => r.data.data);
  },

  create(data: ProspectInput): Promise<Prospect> {
    return api
      .post<{ success: boolean; data: Prospect }>("/prospects", data)
      .then((r) => r.data.data);
  },

  update(id: number, data: ProspectInput): Promise<Prospect> {
    return api
      .put<{ success: boolean; data: Prospect }>(`/prospects/${id}`, data)
      .then((r) => r.data.data);
  },

  delete(id: number): Promise<void> {
    return api.delete(`/prospects/${id}`).then(() => undefined);
  },

  convert(
    id: number,
    options: { writing_user_id?: number; quote_ids?: number[] } = {},
  ): Promise<{ customer_code: string; seeded_policies: Array<{ policy_id: number; policy_number: string; lob: string }> }> {
    return api
      .post<{ success: boolean; customer_code: string; seeded_policies: Array<{ policy_id: number; policy_number: string; lob: string }> }>(
        `/prospects/${id}/convert`,
        options,
      )
      .then((r) => r.data);
  },

  // ── Quotes ────────────────────────────────────────────────────────────────

  listQuotes(prospectId: number): Promise<ProspectQuote[]> {
    return api
      .get<{ success: boolean; data: ProspectQuote[] }>(`/prospects/${prospectId}/quotes`)
      .then((r) => r.data.data);
  },

  createQuote(prospectId: number, data: ProspectQuoteInput): Promise<ProspectQuote> {
    return api
      .post<{ success: boolean; data: ProspectQuote }>(`/prospects/${prospectId}/quotes`, data)
      .then((r) => r.data.data);
  },

  updateQuote(prospectId: number, quoteId: number, data: Partial<ProspectQuoteInput>): Promise<ProspectQuote> {
    return api
      .put<{ success: boolean; data: ProspectQuote }>(`/prospects/${prospectId}/quotes/${quoteId}`, data)
      .then((r) => r.data.data);
  },

  deleteQuote(prospectId: number, quoteId: number): Promise<void> {
    return api.delete(`/prospects/${prospectId}/quotes/${quoteId}`).then(() => undefined);
  },

  // ── X-Dates ───────────────────────────────────────────────────────────────

  listXDates(params: { days?: number; lob?: string; status?: string } = {}): Promise<XDateRecord[]> {
    return api
      .get<{ success: boolean; data: XDateRecord[] }>("/prospects/x-dates", { params })
      .then((r) => r.data.data);
  },

  /**
   * Append a "Email sent" note to the prospect and optionally advance the quote x_date.
   * Call this after opening the mail client — it does NOT send the email itself.
   */
  logEmail(
    prospectId: number,
    opts: { subject?: string; quoteId?: number; reXDate?: boolean },
  ): Promise<{ notes: string }> {
    return api
      .post<{ success: boolean; notes: string }>(`/prospects/${prospectId}/log-email`, {
        subject: opts.subject,
        quote_id: opts.quoteId,
        re_xdate: opts.reXDate ?? false,
      })
      .then((r) => r.data);
  },
};
