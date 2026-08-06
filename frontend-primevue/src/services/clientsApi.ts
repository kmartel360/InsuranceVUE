import { api } from "@/services/api";

// ─── Phone / email entry shapes ────────────────────────────────────────────

export interface PhoneEntry {
  type: string; // 'mobile' | 'home' | 'work' | 'primary' | ...
  number: string;
}

export interface EmailEntry {
  type: string; // 'personal' | 'work' | 'primary' | ...
  email: string;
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

// ─── Policy Event ───────────────────────────────────────────────────────────

export interface PolicyEvent {
  id: number;
  policy_id: number;
  policy_number: string | null;
  transaction_type: string | null;
  transaction_category: string | null;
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

// ─── Policy ─────────────────────────────────────────────────────────────────

export interface Policy {
  id: number;
  policy_number: string;
  line_of_business: string | null;
  line_of_business_id: number | null;
  insurance_company: string | null;
  insurance_company_id: number | null;
  lob_coverage_type: string | null;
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
  events?: PolicyEvent[];
  /** Nested list of named/additional insureds with member details */
  policy_insureds?: PolicyInsured[];
  /** Formatted string of all named insureds, e.g. "John Smith & Mary Smith" */
  named_insureds_display?: string;
  created_at: string | null;
  updated_at: string | null;
  version: number;
}

// ─── Client ─────────────────────────────────────────────────────────────────

export interface Client {
  customer_code: string;
  customer_type: "personal" | "commercial" | null;
  name: string;
  contact: string | null;
  /** Legacy single phone — prefer phones[] */
  phone: string | null;
  /** Legacy single email — prefer emails[] */
  email: string | null;
  phones: PhoneEntry[];
  emails: EmailEntry[];
  address: string | null;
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
  /** True while this account is a prospect (CRM pipeline), not yet a full client. */
  is_prospect: boolean;
  /** Pipeline stage while a prospect (new/contacted/quoted/won/lost); "client" once converted. */
  lifecycle_status: string | null;
  source: "referral" | "cold_call" | "web" | "walk_in" | "other" | null;
  prospect_stage: string | null;
  do_not_solicit: boolean;
  follow_up_date: string | null;
  estimated_annual_premium: number | null;
  created_at: string | null;
  updated_at: string | null;
  version: number;
  total_premium: number | null;
  total_premium_formatted: string | null;
  total_commission: number | null;
  total_commission_formatted: string | null;
  policies?: Policy[];
}

export interface ClientListItem extends Pick<
  Client,
  "customer_code" | "customer_type" | "name" | "phone" | "email" | "city" | "province" | "active"
> {}

export interface ClientsPage {
  clients: ClientListItem[];
  total: number;
  page: number;
  per_page: number;
  pages: number;
}

// ─── API calls ───────────────────────────────────────────────────────────────

// ─── Client Financials ────────────────────────────────────────────────────────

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
  premium: number;
  commission: number;
  statement_month: string | null;
}

export interface ClientFinancials {
  yearly_summary: FinancialYearlySummary[];
  policy_summary: FinancialPolicySummary[];
  transactions: FinancialTransaction[];
  lifetime_commission: number;
  lifetime_premium: number;
}

// ─── Account Member ───────────────────────────────────────────────────────────
// A Member is a GLOBAL identity (person/entity) that can be linked to MULTIPLE
// accounts, each with its own role (member_type/relationship/is_primary) via
// AccountMemberLink. `id` is always the global Member id. The account-scoped
// fields below are populated from the ACTIVE link for whichever account this
// record was fetched/searched under (see `link_id`).

export interface AccountMember {
  id: number;
  /** @deprecated legacy 1:1 column, no longer authoritative — see `accounts[]` on search results */
  customer_code: string;
  /** Account-scoped role for the account this record was fetched under (from AccountMemberLink) */
  member_type: "insured" | "contact" | "entity";
  /** Account-scoped relationship for the account this record was fetched under (from AccountMemberLink) */
  relationship: string | null;
  company_name: string | null; // entity members only
  first_name: string | null; // null for entity members
  last_name: string | null;
  dob: string | null;
  phones: PhoneEntry[];
  emails: EmailEntry[];
  addresses: AddressEntry[];
  /** Account-scoped primary flag for the account this record was fetched under (from AccountMemberLink) */
  is_primary: boolean;
  /** @deprecated obsolete — no longer set by the backend (always false) */
  is_driver_only: boolean;
  notes: string | null;
  google_contact_id: number | null;
  created_at: string;
  updated_at: string;
  /** The AccountMemberLink.id backing the account-scoped fields above (when fetched in an account context) */
  link_id?: number;
  /** Count of accounts this member is currently (actively) linked to */
  account_count?: number;
}

/** Global profile fields only — shared identity data, not account-scoped. */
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

/** Account-scoped link fields only — this account's role for the member. */
export type AccountMemberLinkPayload = {
  member_type: "insured" | "contact" | "entity";
  relationship?: string | null;
  is_primary?: boolean;
};

/**
 * Payload for creating a Member on an account. Either:
 *  - link an EXISTING global member: `{ member_id, ...linkFields }`
 *  - create a brand-new member: `{ ...profileFields, ...linkFields }`
 */
export type CreateMemberPayload =
  | ({ member_id: number } & AccountMemberLinkPayload)
  | (AccountMemberProfilePayload & AccountMemberLinkPayload);

export type UpdateMemberPayload = AccountMemberProfilePayload & Partial<AccountMemberLinkPayload>;

/** @deprecated use CreateMemberPayload / UpdateMemberPayload */
export type AccountMemberPayload = AccountMemberProfilePayload & AccountMemberLinkPayload;

/** One account a global Member is actively linked to (from `/members/search`). */
export interface MemberSearchResultAccount {
  customer_code: string;
  name: string;
  customer_type: string | null;
  active: boolean;
  member_type: "insured" | "contact" | "entity";
  relationship: string | null;
  is_primary: boolean;
}

/** A global Member with all of the accounts they're currently linked to.
 * NOTE: the top-level `member_type`/`relationship`/`is_primary`/`customer_code`
 * fields are still present in the response (dumped from the deprecated
 * AccountMember columns) but are NOT reliable for multi-account members —
 * always use `accounts[]` for the current, per-account role. */
export type MemberSearchResult = AccountMember & {
  accounts: MemberSearchResultAccount[];
};

/** One account entry on a Member's full profile (`/members/<id>`) — includes
 * ended (historical) links, not just active ones. */
export interface MemberDetailAccount extends MemberSearchResultAccount {
  link_id: number;
  end_date: string | null;
}

/** One policy a Member is a named insured on and/or a driver on. */
export interface MemberPolicyRole {
  policy_id: number;
  policy_number: string;
  customer_code: string;
  client_name: string | null;
  line_of_business: string | null;
  role_type: "insured" | "driver";
  role: string;
  is_active: boolean;
}

/** Full profile for the standalone Members page — accounts (incl. history) + policy roles. */
export type MemberDetail = AccountMember & {
  accounts: MemberDetailAccount[];
  policy_roles: MemberPolicyRole[];
};

// ─── Merge duplicate members ──────────────────────────────────────────────────

export interface MergeFieldDiff {
  field: "company_name" | "first_name" | "last_name" | "dob" | "notes";
  survivor_value: string | null;
  duplicate_value: string | null;
}

export interface MergePreview {
  survivor: AccountMember;
  duplicate: AccountMember;
  field_diffs: MergeFieldDiff[];
  duplicate_accounts: { customer_code: string; name: string; member_type: string }[];
  overlapping_account_codes: string[];
  duplicate_policy_insured_count: number;
  duplicate_policy_driver_count: number;
  duplicate_has_auto_profile: boolean;
  survivor_has_auto_profile: boolean;
  duplicate_has_google_contact: boolean;
  survivor_has_google_contact: boolean;
}

export type MergeOverrides = Partial<
  Record<"company_name" | "first_name" | "last_name" | "dob" | "notes", string | null>
>;

export interface ImportedQuotePreview {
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
}

export interface MemberRelationshipType {
  id: number;
  code: string;
  label: string;
  member_type: "insured" | "contact" | "both";
  is_active: boolean;
  sort_order: number;
}

// ─── Member Audit (admin) ─────────────────────────────────────────────────────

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
  /** Exists only as a policy driver — no account link of their own (expected, not a data issue) */
  is_driver_only: boolean;
}

/** Minimal shape MergeMemberDialog needs — MemberSearchResult satisfies this structurally. */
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

// ─── Policy Insured ───────────────────────────────────────────────────────────

export interface PolicyInsured {
  id: number;
  policy_id: number;
  member_id: number;
  role: "named_insured" | "secondary_insured";
  member?: AccountMember;
}

export const clientsApi = {
  list(
    params: {
      page?: number;
      per_page?: number;
      search?: string;
      active?: boolean;
    } = {},
  ): Promise<ClientsPage> {
    return api
      .get<{ data?: ClientsPage } & ClientsPage>("/clients", { params })
      .then((r) => r.data.data ?? (r.data as ClientsPage));
  },

  get(customerCode: string, include?: string[]): Promise<Client> {
    return api
      .get<Client>(`/clients/${customerCode}`, {
        params: include?.length ? { include: include.join(",") } : undefined,
      })
      .then((r) => r.data);
  },

  update(
    customerCode: string,
    data: Partial<Client> & {
      phones?: PhoneEntry[];
      emails?: EmailEntry[];
    },
  ): Promise<Client> {
    return api.put<Client>(`/clients/${customerCode}`, data).then((r) => r.data);
  },

  create(
    data: Partial<Client> & {
      customer_code: string;
      phones: PhoneEntry[];
      emails: EmailEntry[];
    },
  ): Promise<Client> {
    return api.post<Client>("/clients", data).then((r) => r.data);
  },

  getFinancials(customerCode: string): Promise<ClientFinancials> {
    return api
      .get<{ success: boolean; data: ClientFinancials }>(`/clients/${customerCode}/financials`)
      .then((r) => r.data.data);
  },

  // ─── Account Members ───────────────────────────────────────────
  /**
   * Search Member records GLOBALLY (across all accounts) by name/email/phone.
   * Each result includes `accounts[]` — one entry per account this member is
   * ACTIVELY linked to (a member can be linked to multiple accounts, each
   * with its own role/relationship/is_primary).
   */
  searchMembers(params: {
    q: string;
    type?: "insured" | "contact" | "entity";
    limit?: number;
  }): Promise<MemberSearchResult[]> {
    return api
      .get<{ success: boolean; data: MemberSearchResult[] }>("/members/search", { params })
      .then((r) => r.data.data);
  },

  /**
   * Admin audit: flexible Member data-quality filter. All params are
   * optional and combine with AND (e.g. link_status=linked +
   * missing_address=true + missing_dob=true). link_status refers to the
   * member's Google contact link, not their account link.
   */
  auditMembers(params: {
    link_status?: "any" | "linked" | "unlinked";
    missing_phone?: boolean;
    missing_email?: boolean;
    missing_address?: boolean;
    missing_dob?: boolean;
    missing_account?: boolean;
    include_driver_only?: boolean;
    page?: number;
    per_page?: number;
  }): Promise<AuditMembersPage> {
    return api
      .get<{ success: boolean; data: AuditMembersPage }>("/members/audit", { params })
      .then((r) => r.data.data);
  },

  listMembers(customerCode: string): Promise<AccountMember[]> {
    return api
      .get<{ success: boolean; data: AccountMember[] }>(`/clients/${customerCode}/members`)
      .then((r) => r.data.data);
  },

  /** Full global profile for a member (all accounts incl. history + policy roles). */
  getMemberDetail(memberId: number): Promise<MemberDetail> {
    return api
      .get<{ success: boolean; data: MemberDetail }>(`/members/${memberId}`)
      .then((r) => r.data.data);
  },

  /**
   * Update a global Member's profile fields (name/dob/phones/emails/addresses/
   * notes) — not scoped to any account. Use this from the standalone Members
   * pages instead of `updateMember()`, which requires a customerCode.
   */
  updateMemberGlobal(
    memberId: number,
    payload: AccountMemberProfilePayload,
  ): Promise<AccountMember> {
    return api
      .put<{ success: boolean; data: AccountMember }>(`/members/${memberId}`, payload)
      .then((r) => r.data.data);
  },

  /** Preview a merge (diffs, account overlaps, counts) without writing anything. */
  mergePreview(survivorId: number, duplicateId: number): Promise<MergePreview> {
    return api
      .get<{ success: boolean; data: MergePreview }>(
        `/members/${survivorId}/merge-preview/${duplicateId}`,
      )
      .then((r) => r.data.data);
  },

  /** Merge a duplicate member into the survivor. Destructive — the duplicate row is deleted. */
  mergeMembers(
    survivorId: number,
    duplicateId: number,
    overrides?: MergeOverrides,
  ): Promise<AccountMember> {
    return api
      .post<{ success: boolean; data: AccountMember }>(`/members/${survivorId}/merge`, {
        duplicate_id: duplicateId,
        overrides,
      })
      .then((r) => r.data.data);
  },

  /**
   * Permanently delete a global Member record — removes every account
   * link, policy insured/driver role, and auto profile. Destructive and
   * irreversible; callers must confirm with the user first. NOT the same
   * as `deleteMember()`, which only soft-deletes the per-account link.
   */
  deleteMemberGlobal(memberId: number): Promise<void> {
    return api.delete(`/members/${memberId}`).then(() => undefined);
  },

  /** Link an existing member (`member_id`) or create a brand-new one on this account. */
  createMember(customerCode: string, payload: CreateMemberPayload): Promise<AccountMember> {
    return api
      .post<{ success: boolean; data: AccountMember }>(`/clients/${customerCode}/members`, payload)
      .then((r) => r.data.data);
  },

  updateMember(
    customerCode: string,
    memberId: number,
    payload: UpdateMemberPayload,
  ): Promise<AccountMember> {
    return api
      .put<{ success: boolean; data: AccountMember }>(
        `/clients/${customerCode}/members/${memberId}`,
        payload,
      )
      .then((r) => r.data.data);
  },

  deleteMember(customerCode: string, memberId: number): Promise<void> {
    return api.delete(`/clients/${customerCode}/members/${memberId}`).then(() => undefined);
  },

  /** Generate a unique 6-digit customer code (server-side collision check). */
  generateCode(): Promise<string> {
    return api
      .get<{ success: boolean; data: { customer_code: string } }>("/clients/generate-code")
      .then((r) => r.data.data.customer_code);
  },

  // ─── Relationship types (lookup) ───────────────────────────────
  listRelationshipTypes(activeOnly = true): Promise<MemberRelationshipType[]> {
    return api
      .get<{ success: boolean; data: MemberRelationshipType[] }>("/member-relationship-types", {
        params: { active: activeOnly ? "true" : "false" },
      })
      .then((r) => r.data.data);
  },
  importQuotePreview(customerCode: string, file: File, quoteType: "auto" | "home") {
    const form = new FormData();
    form.append("file", file);
    form.append("quote_type", quoteType);
    return api
      .post<{ success: boolean; data: ImportedQuotePreview }>(
        `/clients/${customerCode}/quotes/import-pdf`,
        form,
        {
          headers: { "Content-Type": "multipart/form-data" },
        },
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
      }>(`/clients/${customerCode}/quotes/import`, payload)
      .then((r) => r.data.data);
  },
};
