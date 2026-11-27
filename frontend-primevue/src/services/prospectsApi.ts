import type { components } from "@/api/generated/schema";
import { api } from "@/services/api";
import type { AddressEntry, EmailEntry, PhoneEntry, Policy } from "@/services/accountsApi";
import type { AppliedQuoteResult } from "@/modules/policy-rewrite/services/autoEditor";
import type { PolicyRewriteLineQuote } from "@/services/policyRewriteApi";

type ApiSchemas = components["schemas"];

// ─── Types ────────────────────────────────────────────────────────────────────

export type ProspectStatus = "new" | "contacted" | "quoted" | "won" | "lost";
export type ProspectSource = "referral" | "cold_call" | "web" | "walk_in" | "other";
export type CustomerType = ApiSchemas["ProspectResponse"]["customer_type"];
export type ProspectResponse = ApiSchemas["ProspectResponse"];
export type XDateRecordResponse = ApiSchemas["XDateRecordResponse"];

/** Lightweight open rewrite draft; IDs never refer to legacy Policy/PolicyTerm rows. */
export type ProspectQuote = Pick<
  PolicyRewriteLineQuote,
  | "id"
  | "version"
  | "client_customer_code"
  | "status"
  | "policy_number"
  | "insurance_company_name"
  | "line_of_business_name"
  | "coverage_type"
  | "contract_type"
  | "start_date"
  | "expiry_date"
  | "premium"
>;

/** Flat record returned by GET /prospects/x-dates — a quote plus x-date metadata. */
export interface XDateRecord extends ProspectQuote {
  /** Active X-date (follow-up override if deferred, otherwise quote start_date). */
  x_date?: string;
  x_date_follow_up_date?: string | null;
  /** Days between today and the active x-date; negative = overdue */
  days_remaining: number;
  /** True when the active x-date is in the past (within the 14-day grace window) */
  overdue: boolean;
  prospect: {
    id: string;
    version: number;
    display_name: string;
    status: ProspectStatus | null;
    do_not_solicit: boolean;
    emails: Array<{ type: string; email: string }>;
    phones: Array<{ type: string; number: string }>;
  };
}

export type XDateAction = ApiSchemas["XDateActionRequest"]["action"];
export type XDateActionResult = ApiSchemas["XDateActionResultResponse"];

export interface Prospect {
  /** 6-digit customer_code — a prospect IS a Client row flagged is_prospect=true. */
  id: string;
  version: number;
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
  /** Open rewrite drafts for this prospect (excludes issued and withdrawn terms). */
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

  /** Defer an X-date by 1 year or ignore it without modifying quote dates or withdrawing the draft. */
  actOnXDate(
    quoteId: number,
    payload: { version: number; action: XDateAction },
  ): Promise<XDateActionResult> {
    return api
      .post<{ success: boolean; data: XDateActionResult }>(
        `/prospects/x-dates/${quoteId}/action`,
        payload,
      )
      .then((r) => r.data.data);
  },

  /** Log mail-app opening and optionally schedule an Account follow-up, without re-dating a quote. */
  logEmail(
    prospectId: string,
    opts: {
      subject: string;
      version: number;
      quoteId: number;
      quoteVersion: number;
      scheduleFollowUp: boolean;
    },
  ): Promise<{ notes: string; version: number; follow_up_date: string | null }> {
    return api
      .post<{
        success: boolean;
        notes: string;
        version: number;
        follow_up_date: string | null;
      }>(`/prospects/${prospectId}/log-email`, {
        subject: opts.subject,
        version: opts.version,
        quote_id: opts.quoteId,
        quote_version: opts.quoteVersion,
        schedule_follow_up: opts.scheduleFollowUp,
      })
      .then((r) => r.data);
  },
};
