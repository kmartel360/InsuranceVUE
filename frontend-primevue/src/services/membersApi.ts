import type { components } from "@/api/generated/schema";
import { api } from "@/services/api";
import type {
  AccountMember,
  AccountMemberProfilePayload,
  CreateMemberPayload,
  UpdateMemberPayload,
  MergeOverrides,
  MergePrimaryChoices,
  MemberSearchResult,
  MemberDetail,
  MergePreview,
  MemberRelationshipType,
  AuditMembersPage,
} from "@/services/accountsApi";

type ApiSchemas = components["schemas"];

export type MemberEnvelopeResponse = ApiSchemas["MemberEnvelopeResponse"];
export type MembersListEnvelopeResponse = ApiSchemas["MembersListEnvelopeResponse"];
export type MemberDetailEnvelopeResponse = ApiSchemas["MemberDetailEnvelopeResponse"];
export type MemberSearchEnvelopeResponse = ApiSchemas["MemberSearchEnvelopeResponse"];
export type MemberRelationshipTypesListResponse = ApiSchemas["MemberRelationshipTypesListResponse"];
export type MemberMergeRequest = ApiSchemas["MemberMergeRequest"];

// Re-export all member types so consumers can import from a single place
export type {
  AccountMember,
  AccountMemberProfilePayload,
  AccountMemberLinkPayload,
  AccountMemberPayload,
  CreateMemberPayload,
  UpdateMemberPayload,
  MemberSearchResultAccount,
  MemberSearchResult,
  MemberDetailAccount,
  MemberPolicyRole,
  MemberDetail,
  MergeFieldDiff,
  MergePreview,
  MergeOverrides,
  MergeContactField,
  MergePrimaryChoices,
  MergeCandidate,
  MemberRelationshipType,
  AuditMemberRow,
  AuditMembersPage,
} from "@/services/accountsApi";

// ─── API ──────────────────────────────────────────────────────────────────────

export const membersApi = {
  /**
   * Search Member records globally (across all accounts) by name/email/phone.
   * Each result includes `accounts[]` — one entry per account this member is
   * actively linked to.
   */
  search(params: {
    q: string;
    type?: "insured" | "contact" | "entity";
    limit?: number;
  }): Promise<MemberSearchResult[]> {
    return api
      .get<{ success: boolean; data: MemberSearchResult[] }>("/members/search", { params })
      .then((r) => r.data.data);
  },

  /**
   * Admin audit: flexible member data-quality filter.
   */
  audit(params: {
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

  /** List members actively linked to an account. */
  listForAccount(customerCode: string): Promise<AccountMember[]> {
    return api
      .get<{ success: boolean; data: AccountMember[] }>(`/accounts/${customerCode}/members`)
      .then((r) => r.data.data);
  },

  /** Full global profile — all accounts (incl. history) + policy roles. */
  get(memberId: number): Promise<MemberDetail> {
    return api
      .get<{ success: boolean; data: MemberDetail }>(`/members/${memberId}`)
      .then((r) => r.data.data);
  },

  /**
   * Update global Member profile fields (not account-scoped).
   * Use from the standalone Members page.
   */
  update(memberId: number, payload: AccountMemberProfilePayload & { version: number }): Promise<AccountMember> {
    return api
      .put<{ success: boolean; data: AccountMember }>(`/members/${memberId}`, payload)
      .then((r) => r.data.data);
  },

  /** Preview a merge without writing anything. */
  mergePreview(survivorId: number, duplicateId: number): Promise<MergePreview> {
    return api
      .get<{ success: boolean; data: MergePreview }>(
        `/members/${survivorId}/merge-preview/${duplicateId}`,
      )
      .then((r) => r.data.data);
  },

  /** Merge a duplicate into the survivor. The duplicate row is deleted. */
  merge(
    survivorId: number,
    duplicateId: number,
    overrides?: MergeOverrides,
    primaryChoices?: MergePrimaryChoices,
    previewToken?: string,
    survivorVersion?: number,
    duplicateVersion?: number,
  ): Promise<AccountMember> {
    return api
      .post<{ success: boolean; data: AccountMember }>(`/members/${survivorId}/merge`, {
        duplicate_id: duplicateId,
        overrides,
        primary_choices: primaryChoices,
        preview_token: previewToken,
        survivor_version: survivorVersion,
        duplicate_version: duplicateVersion,
      })
      .then((r) => r.data.data);
  },

  /** Permanently delete a global Member record (irreversible). */
  delete(memberId: number, version: number): Promise<void> {
    return api.delete(`/members/${memberId}`, { data: { version } }).then(() => undefined);
  },

  /** Link an existing member or create a new one on this account. */
  linkToAccount(customerCode: string, payload: CreateMemberPayload): Promise<AccountMember> {
    return api
      .post<{ success: boolean; data: AccountMember }>(`/accounts/${customerCode}/members`, payload)
      .then((r) => r.data.data);
  },

  /** Update profile and/or account-scoped link fields. */
  updateOnAccount(
    customerCode: string,
    memberId: number,
    payload: UpdateMemberPayload,
    versions: { member_version?: number; account_version?: number } = {},
  ): Promise<AccountMember> {
    return api
      .put<{ success: boolean; data: AccountMember }>(
        `/accounts/${customerCode}/members/${memberId}`,
        { ...payload, ...versions },
      )
      .then((r) => r.data.data);
  },

  /** Soft-delete the account link (remove from this account's contacts). */
  unlinkFromAccount(customerCode: string, memberId: number, accountVersion: number): Promise<void> {
    return api
      .delete(`/accounts/${customerCode}/members/${memberId}`, { data: { account_version: accountVersion } })
      .then(() => undefined);
  },

  listRelationshipTypes(activeOnly = true): Promise<MemberRelationshipType[]> {
    return api
      .get<{ success: boolean; data: MemberRelationshipType[] }>("/member-relationship-types", {
        params: { active: activeOnly ? "true" : "false" },
      })
      .then((r) => r.data.data);
  },
};
