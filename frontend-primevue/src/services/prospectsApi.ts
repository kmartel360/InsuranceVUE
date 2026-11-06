import { api } from "@/services/api";
import type { AddressEntry, EmailEntry, PhoneEntry, Policy } from "@/services/accountsApi";
import type { AppliedQuoteResult } from "@/services/autoPolicyApi";

// ─── Types ────────────────────────────────────────────────────────────────────

export type ProspectStatus = "new" | "contacted" | "quoted" | "won" | "lost";
export type ProspectSource = "referral" | "cold_call" | "web" | "walk_in" | "other";
export type CustomerType = "personal" | "commercial";

/**
 * A prospect "quote" is just a regular Policy (PolicyTerm) row that hasn't been
 * issued yet (`issued_at === null`). Quotes are created/edited/issued through the
 * same generic Policy endpoints used everywhere else — see NewPolicyDialog.vue /
 * EditQuoteDialog.vue / IssueQuoteDialog.vue (the same components the Account
 * Detail page's Quotes tab uses).
 */
export type ProspectQuote = Policy;

/** Flat record returned by GET /prospects/x-dates — a quote plus x-date metadata. */
export interface XDateRecord extends Policy {
  /** Days between today and start_date (the x-date); negative = overdue */
  days_remaining: number;
  /** True when start_date is in the past (within the 14-day grace window) */
  overdue: boolean;
  prospect: {
    id: string;
    display_name: string;
    status: ProspectStatus;
    do_not_solicit: boolean;
    emails: Array<{ type: string; email: string }>;
    phones: Array<{ type: string; number: string }>;
  };
}

export interface Prospect {
  /** 6-digit customer_code — a prospect IS a Client row flagged is_prospect=true. */
  id: string;
  customer_code: string;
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
  lifecycle_status: string | null;
  prospect_stage: string | null;
  is_prospect: boolean;
  /** Derived from this prospect's open quotes' LOBs — not independently editable. */
  lines_of_business_interest: string[];
  estimated_annual_premium: number | null;
  do_not_solicit: boolean;
  notes: string | null;
  follow_up_date: string | null;
  created_at: string;
  updated_at: string;
  /** Open (unissued) quotes for this prospect. */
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
  brokerage_id?: number | null;
  branch_id?: number | null;
  assigned_user_id?: number | null;
}

export interface ProspectAutoQuoteMemberCommand {
  key: string;
  member_id?: number;
  first_name?: string;
  last_name?: string;
  dob?: string | null;
  relationship?: string | null;
  phones?: PhoneEntry[];
  emails?: EmailEntry[];
  addresses?: AddressEntry[];
  merge_contacts?: boolean;
  member_version?: number;
}

export interface ProspectAutoQuoteIntakePayload {
  existing_customer_code?: string | null;
  account_name?: string | null;
  members: ProspectAutoQuoteMemberCommand[];
  named_insured_key: string;
  driver_member_keys: string[];
  extracted: AppliedQuoteResult;
  start_date?: string | null;
  expiry_date?: string | null;
  premium?: number | null;
  insurer_name?: string | null;
  insurance_company_id?: number | null;
  line_of_business_id?: number | null;
}

export interface ProspectAutoQuoteIntakeResult {
  customer_code: string;
  account_name: string;
  policy: Policy;
  auto_policy_id: number;
  quote_type: "auto";
  premium: number | null;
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
  importAutoQuote(payload: ProspectAutoQuoteIntakePayload): Promise<ProspectAutoQuoteIntakeResult> {
    return api
      .post<{ success: boolean; data: ProspectAutoQuoteIntakeResult }>(
        "/prospects/import-auto-quote",
        payload,
      )
      .then((r) => r.data.data);
  },

  list(
    params: {
      status?: ProspectStatus;
      source?: ProspectSource;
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

  get(id: string): Promise<Prospect> {
    return api
      .get<{ success: boolean; data: Prospect }>(`/prospects/${id}`)
      .then((r) => r.data.data);
  },

  create(data: ProspectInput): Promise<Prospect> {
    return api
      .post<{ success: boolean; data: Prospect }>("/prospects", data)
      .then((r) => r.data.data);
  },

  update(id: string, data: ProspectInput): Promise<Prospect> {
    return api
      .put<{ success: boolean; data: Prospect }>(`/prospects/${id}`, data)
      .then((r) => r.data.data);
  },

  delete(id: string): Promise<void> {
    return api.delete(`/prospects/${id}`).then(() => undefined);
  },

  /**
   * Convert a prospect to a client — a pure state change (is_prospect flips to false
   * on the same Client record). No new client is created and quotes are not copied;
   * they already belong to this customer_code and remain as-is after conversion.
   */
  convert(id: string, version: number): Promise<{ customer_code: string; version: number }> {
    return api
      .post<{ success: boolean; customer_code: string; version: number }>(
        `/prospects/${id}/convert`,
        { version },
      )
      .then((r) => r.data);
  },

  // ── X-Dates ───────────────────────────────────────────────────────────────

  listXDates(
    params: { days?: number; lob?: string; status?: string } = {},
  ): Promise<XDateRecord[]> {
    return api
      .get<{ success: boolean; data: XDateRecord[] }>("/prospects/x-dates", { params })
      .then((r) => r.data.data);
  },

  /**
   * Append an "Email sent" note to the prospect and optionally push a quote's x-date
   * (its start_date + expiry_date, preserving the term length) out by a year.
   * Call this after opening the mail client — it does NOT send the email itself.
   */
  logEmail(
    prospectId: string,
    opts: { subject?: string; policyId?: number; advanceXDate?: boolean },
  ): Promise<{ notes: string }> {
    return api
      .post<{ success: boolean; notes: string }>(`/prospects/${prospectId}/log-email`, {
        subject: opts.subject,
        policy_id: opts.policyId,
        advance_x_date: opts.advanceXDate ?? false,
      })
      .then((r) => r.data);
  },
};
