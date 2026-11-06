import { api } from "@/services/api";

// ─── Shared primitives ────────────────────────────────────────────────────────

export interface PhoneEntry {
  type: string;
  number: string;
  is_primary?: boolean;
}

export interface EmailEntry {
  type: string;
  email: string;
  is_primary?: boolean;
}

export interface AddressEntry {
  type: "mailing" | "home" | "billing" | "other";
  is_primary: boolean;
  address1: string;
  address2: string | null;
  city: string;
  province: string;
  postal_code: string;
}

// ─── Policy Event ─────────────────────────────────────────────────────────────

export interface PolicyEvent {
  id: number;
  policy_id: number;
  policy_version: number | null;
  policy_number: string | null;
  transaction_type: string | null;
  transaction_category: string | null;
  status?: "pending" | "confirmed" | "paid";
  start_date: string | null;
  expiry_date: string | null;
  transaction_date: string | null;
  premium: string | null;
  commission_rate: string | null;
  actual_commission: string | null;
  statement_month: string | null;
  notes: string | null;
  created_at: string | null;
  updated_at: string | null;
}

// ─── Member types (defined here to avoid circular deps with membersApi) ───────

export interface AccountMember {
  id: number;
  version: number;
  /** Customer code of the account this member record was fetched/linked through. */
  customer_code: string;
  member_type: "insured" | "contact" | "entity";
  relationship: string | null;
  company_name: string | null;
  first_name: string | null;
  last_name: string | null;
  dob: string | null;
  phones: PhoneEntry[];
  emails: EmailEntry[];
  addresses: AddressEntry[];
  is_primary: boolean;
  notes: string | null;
  google_contact_id: number | null;
  created_at: string;
  updated_at: string;
  link_id?: number;
  account_count?: number;
  account_version?: number;
}

export type AccountMemberProfilePayload = Partial<
  Pick<
    AccountMember,
    | "company_name"
    | "first_name"
    | "last_name"
    | "dob"
    | "phones"
    | "emails"
    | "addresses"
    | "notes"
  >
>;

export type AccountMemberLinkPayload = {
  member_type: "insured" | "contact" | "entity";
  relationship?: string | null;
  is_primary?: boolean;
};

export type CreateMemberPayload =
  | ({ member_id: number } & AccountMemberLinkPayload & { account_version: number })
  | (AccountMemberProfilePayload & AccountMemberLinkPayload & { account_version: number });

export type AccountMemberCreateCommand =
  | ({ member_id: number } & AccountMemberLinkPayload)
  | (AccountMemberProfilePayload & AccountMemberLinkPayload);

export type UpdateMemberPayload = AccountMemberProfilePayload & Partial<AccountMemberLinkPayload>;

/** @deprecated use CreateMemberPayload / UpdateMemberPayload */
export type AccountMemberPayload = AccountMemberProfilePayload & AccountMemberLinkPayload;

export interface MemberSearchResultAccount {
  customer_code: string;
  name: string;
  customer_type: string | null;
  active: boolean;
  member_type: "insured" | "contact" | "entity";
  relationship: string | null;
  is_primary: boolean;
}

export type MemberSearchResult = AccountMember & {
  accounts: MemberSearchResultAccount[];
};

export interface MemberDetailAccount extends MemberSearchResultAccount {
  link_id: number;
  end_date: string | null;
}

export interface MemberPolicyRole {
  policy_id: number | null;
  policy_kind: "policy_term" | "auto_policy";
  auto_policy_id: number | null;
  removed_date: string | null;
  policy_number: string;
  customer_code: string | null;
  client_name: string | null;
  line_of_business: string | null;
  role_type: "insured" | "driver";
  role: string;
  is_active: boolean;
}

export type MemberDetail = AccountMember & {
  accounts: MemberDetailAccount[];
  policy_roles: MemberPolicyRole[];
};

export interface MergeFieldDiff {
  field: "company_name" | "first_name" | "last_name" | "dob" | "notes";
  survivor_value: string | null;
  duplicate_value: string | null;
}

export interface MergeRoleCollision {
  policy_id: number;
  policy_number: string | null;
  duplicate_role: string;
  survivor_role: string;
}

export interface MergePreview {
  survivor: AccountMember;
  duplicate: AccountMember;
  field_diffs: MergeFieldDiff[];
  duplicate_accounts: { customer_code: string; name: string; member_type: string }[];
  overlapping_account_codes: string[];
  duplicate_policy_insured_count: number;
  duplicate_policy_driver_count: number;
  role_collisions: MergeRoleCollision[];
  duplicate_has_auto_profile: boolean;
  survivor_has_auto_profile: boolean;
  duplicate_has_google_contact: boolean;
  survivor_has_google_contact: boolean;
  contact_merge: {
    field: MergeContactField;
    entries: Record<string, unknown>[];
    primary_indices: number[];
    requires_primary_choice: boolean;
  }[];
  preview_token: string;
}

export type MergeContactField = "phones" | "emails" | "addresses";
export type MergePrimaryChoices = Partial<Record<MergeContactField, number>>;

export interface AccountMergePreview {
  target_customer_code: string;
  target_name: string;
  other_customer_code: string;
  other_name: string;
  target_version: number;
  source_version: number;
  policies_count: number;
  events_count: number;
  activities_count: number;
  preview_token: string;
  records: { kind: string; count: number; ids_sample: number[] }[];
  member_links_count: number;
  member_links_duplicate_count: number;
  member_links_ended_ids: number[];
  member_links_demoted_ids: number[];
  google_links_count: number;
  google_links_coalesced_ids: number[];
}

export type MergeOverrides = Partial<
  Record<"company_name" | "first_name" | "last_name" | "dob" | "notes", string | null>
>;

export interface MemberRelationshipType {
  id: number;
  code: string;
  label: string;
  member_type: "insured" | "contact" | "both";
  is_active: boolean;
  sort_order: number;
}

export interface AuditMemberRow {
  id: number;
  name: string;
  is_entity: boolean;
  phones: PhoneEntry[];
  emails: EmailEntry[];
  addresses: Record<string, unknown>[];
  created_at: string | null;
  account_count: number;
  has_google_contact: boolean;
  has_phone: boolean;
  has_email: boolean;
  has_address: boolean;
  has_dob: boolean;
  is_driver_only: boolean;
}

export interface MergeCandidate {
  id: number;
  member_type: "insured" | "contact" | "entity";
  company_name: string | null;
  first_name: string | null;
  last_name: string | null;
  accounts: { customer_code: string; name: string; member_type: string }[];
}

export interface AuditMembersPage {
  members: AuditMemberRow[];
  total: number;
  page: number;
  per_page: number;
}

// ─── Policy ───────────────────────────────────────────────────────────────────

export interface PolicyInsured {
  id: number;
  policy_id: number;
  member_id: number;
  role: "named_insured" | "secondary_insured";
  member?: AccountMember;
}

export interface PolicyInformationDraft {
  policy_number: string;
  billing_type: string;
  insurance_company_id: number | null;
  start_date: string | null;
  expiry_date: string | null;
  premium: number | null;
  named_insured_ids: number[];
  mailing_same_as_account: boolean;
  mailing_address1: string | null;
  mailing_address2: string | null;
  mailing_city: string | null;
  mailing_province: string | null;
  mailing_postal_code: string | null;
  risk_same_as_mailing: boolean;
  risk_address1: string | null;
  risk_address2: string | null;
  risk_city: string | null;
  risk_province: string | null;
  risk_postal_code: string | null;
}

export interface Policy {
  id: number;
  policy_number: string;
  line_of_business: string | null;
  line_of_business_id: number | null;
  insurance_company: string | null;
  insurance_company_id: number | null;
  lob_coverage_type: string | null;
  // Explicit CoverageTemplate assigned to this policy's LOB — if set, routing
  // should go straight to the v2 commercial coverage page regardless of auto/home keyword matching.
  coverage_template_id: number | null;
  start_date: string | null;
  expiry_date: string | null;
  is_renewal: boolean;
  term_type: string | null;
  issued_at: string | null;
  premium: string | null;
  latest_premium: string | null;
  is_active: boolean;
  policy_status: string;
  cancellation_date: string | null;
  billing_type: string;
  commission_rate: string | null;
  actual_commission: string | null;
  commission_agreement_id: number | null;
  branch_id?: number | null;
  writing_user_id?: number | null;
  servicing_user_id?: number | null;
  renewal_status?: string;
  mailing_same_as_account?: boolean;
  mailing_address1?: string | null;
  mailing_address2?: string | null;
  mailing_city?: string | null;
  mailing_province?: string | null;
  mailing_postal_code?: string | null;
  risk_same_as_mailing?: boolean;
  risk_address1?: string | null;
  risk_address2?: string | null;
  risk_city?: string | null;
  risk_province?: string | null;
  risk_postal_code?: string | null;
  events?: PolicyEvent[];
  policy_insureds?: PolicyInsured[];
  named_insureds_display?: string;
  created_at: string | null;
  updated_at: string | null;
  version: number;
  auto_policy_id?: number | null;
  home_policy_id?: number | null;
  has_commercial_coverage?: boolean;
}

// ─── Account (DB table: account; was Client) ─────────────────────────────────

export interface Account {
  customer_code: string;
  customer_type: "personal" | "commercial" | null;
  name: string;
  contact: string | null;
  phones: PhoneEntry[];
  emails: EmailEntry[];
  /** Computed from `phones[]` (first entry marked `type: "primary"`, else the first entry) */
  primary_phone: string | null;
  /** Computed from `emails[]` (first entry marked `type: "primary"`, else the first entry) */
  primary_email: string | null;
  address1: string | null;
  address2: string | null;
  city: string | null;
  province: string | null;
  postal_code: string | null;
  notes: string | null;
  active: boolean;
  brokerage_id: number | null;
  branch_id: number | null;
  writing_user_id: number | null;
  is_prospect: boolean;
  lifecycle_status: string | null;
  source: "referral" | "cold_call" | "web" | "walk_in" | "other" | null;
  prospect_stage: string | null;
  do_not_solicit: boolean;
  follow_up_date: string | null;
  estimated_annual_premium: number | null;
  created_at: string | null;
  updated_at: string | null;
  version: number;
  policy_rewrite_enabled?: boolean;
  policy_rewrite_available?: boolean;
  policy_rewrite_global_enabled?: boolean;
  total_premium: number | null;
  total_premium_formatted: string | null;
  total_commission: number | null;
  total_commission_formatted: string | null;
  policies?: Policy[];
}

/** @deprecated renamed to Account */
export type Client = Account;

export interface AccountListItem extends Pick<
  Account,
  | "customer_code"
  | "customer_type"
  | "name"
  | "primary_phone"
  | "primary_email"
  | "city"
  | "province"
  | "active"
> {}

/** @deprecated renamed to AccountListItem */
export type ClientListItem = AccountListItem;

export interface AccountsPage {
  clients: AccountListItem[];
  total: number;
  page: number;
  per_page: number;
  pages: number;
}

/** @deprecated renamed to AccountsPage */
export type ClientsPage = AccountsPage;

// ─── Account Financials ───────────────────────────────────────────────────────

export interface FinancialYearlySummary {
  year: number;
  new_biz_commission: number;
  renewal_commission: number;
  total_commission: number;
  total_premium: number;
}

export interface FinancialPolicySummary {
  policy_number: string;
  line_of_business: string | null;
  insurance_company: string | null;
  total_premium: number;
  total_commission: number;
  first_date: string | null;
  last_date: string | null;
}

export interface FinancialTransaction {
  id: number;
  date: string;
  policy_number: string | null;
  type: string | null;
  lob: string | null;
  insurer: string | null;
  premium: number | null;
  commission: number | null;
  statement_month: string | null;
}

export interface AccountFinancials {
  yearly_summary: FinancialYearlySummary[];
  policy_summary: FinancialPolicySummary[];
  transactions: FinancialTransaction[];
  lifetime_commission: number;
  lifetime_premium: number;
}

/** @deprecated renamed to AccountFinancials */
export type ClientFinancials = AccountFinancials;

export interface PolicyRewriteEnrollment {
  policy_rewrite_enabled: boolean;
  policy_rewrite_available: boolean;
  policy_rewrite_global_enabled: boolean;
  version: number;
}

// ─── Quote import ─────────────────────────────────────────────────────────────

export interface ImportedQuotePreview {
  auto_preview?: import("./autoPolicyApi").AppliedQuoteResult;
  quote_type: "auto" | "home";
  summary: Record<string, unknown>;
  premium: number | null;
  policy_number: string;
  extracted: Record<string, unknown>;
  suggested_insurance_company_id: number | null;
  suggested_insurance_company_name: string | null;
  suggested_line_of_business_id: number | null;
  suggested_line_of_business_name: string | null;
  suggested_start_date: string | null;
  /** Present when quote_type === "auto" — pre-mapped onto AutoVehicle shape (minus id/vehicle_uuid). */
  mapped_vehicles?: Record<string, unknown>[];
  /** Present when quote_type === "auto" — pre-mapped onto AutoDriver shape (minus id). */
  mapped_drivers?: Record<string, unknown>[];
  /** Present when quote_type === "home" — pre-mapped onto HomePolicyDetail shape. */
  mapped_detail?: Record<string, unknown>;
}

export interface AccountSearchResult {
  customer_code: string;
  customer_type: string | null;
  name: string;
  email: string | null;
  phone: string | null;
  city: string | null;
  province: string | null;
  matching_policy: string | null;
}

// ─── API ──────────────────────────────────────────────────────────────────────

export const accountsApi = {
  search(query: string, limit = 10): Promise<AccountSearchResult[]> {
    return api
      .get<AccountSearchResult[]>("/accounts/search", {
        params: { q: query, limit },
      })
      .then((r) => r.data);
  },

  mergePreview(targetCode: string, sourceCode: string): Promise<AccountMergePreview> {
    return api
      .post<{ preview: AccountMergePreview }>(`/accounts/${targetCode}/merge/${sourceCode}`, {
        dry_run: true,
      })
      .then((r) => r.data.preview);
  },

  merge(
    targetCode: string,
    sourceCode: string,
    previewToken: string,
    targetVersion: number,
    sourceVersion: number,
  ): Promise<void> {
    return api
      .post(`/accounts/${targetCode}/merge/${sourceCode}`, {
        preview_token: previewToken,
        target_version: targetVersion,
        source_version: sourceVersion,
      })
      .then(() => undefined);
  },

  list(
    params: { page?: number; per_page?: number; search?: string; active?: boolean } = {},
  ): Promise<AccountsPage> {
    return api
      .get<{ data?: AccountsPage } & AccountsPage>("/accounts", { params })
      .then((r) => r.data.data ?? (r.data as AccountsPage));
  },

  get(customerCode: string, include?: string[]): Promise<Account> {
    return api
      .get<Account>(`/accounts/${customerCode}`, {
        params: include?.length ? { include: include.join(",") } : undefined,
      })
      .then((r) => r.data);
  },

  update(
    customerCode: string,
    data: Partial<Account> & { version: number; phones?: PhoneEntry[]; emails?: EmailEntry[] },
  ): Promise<Account> {
    return api.put<Account>(`/accounts/${customerCode}`, data).then((r) => r.data);
  },

  setPolicyRewriteEnrollment(
    customerCode: string,
    enabled: boolean,
    version: number,
  ): Promise<PolicyRewriteEnrollment> {
    return api
      .put<{ success: boolean; data: PolicyRewriteEnrollment }>(
        `/accounts/${customerCode}/policy-rewrite`,
        { enabled, version },
      )
      .then((r) => r.data.data);
  },

  create(
    data: Partial<Account> & {
      customer_code: string;
      phones?: PhoneEntry[];
      emails?: EmailEntry[];
      members?: AccountMemberCreateCommand[];
    },
  ): Promise<Account> {
    return api.post<Account>("/accounts", data).then((r) => r.data);
  },

  getFinancials(customerCode: string): Promise<AccountFinancials> {
    return api
      .get<{ success: boolean; data: AccountFinancials }>(`/accounts/${customerCode}/financials`)
      .then((r) => r.data.data);
  },

  generateCode(): Promise<string> {
    return api
      .get<{ success: boolean; data: { customer_code: string } }>("/accounts/generate-code")
      .then((r) => r.data.data.customer_code);
  },

  importQuotePreview(customerCode: string, file: File, quoteType: "auto" | "home") {
    const form = new FormData();
    form.append("file", file);
    form.append("quote_type", quoteType);
    return api
      .post<{ success: boolean; data: ImportedQuotePreview }>(
        `/accounts/${customerCode}/quotes/import-pdf`,
        form,
        { headers: { "Content-Type": "multipart/form-data" } },
      )
      .then((r) => r.data.data);
  },

  createImportedQuote(
    customerCode: string,
    payload: {
      quote_type: "auto" | "home";
      extracted: Record<string, unknown>;
      policy_number?: string;
      start_date?: string | null;
      expiry_date?: string | null;
      premium?: number | null;
      insurance_company_id?: number | null;
      line_of_business_id?: number | null;
    },
  ) {
    return api
      .post<{
        success: boolean;
        data: { policy: Policy; quote_type: "auto" | "home"; premium: number | null };
      }>(`/accounts/${customerCode}/quotes/import`, payload)
      .then((r) => r.data.data);
  },
};
