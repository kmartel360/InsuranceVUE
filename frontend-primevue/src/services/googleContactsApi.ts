import { api } from "@/services/api";

export interface GoogleContactEmail {
  value: string;
  type: string;
}

export interface GoogleContactPhone {
  value: string;
  type: string;
}

export interface GoogleContact {
  id: number;
  google_resource_name: string;
  display_name: string | null;
  given_name: string | null;
  family_name: string | null;
  organization: string | null;
  photo_url: string | null;
  emails: GoogleContactEmail[];
  phone_numbers: GoogleContactPhone[];
  google_address1: string | null;
  google_city: string | null;
  google_province: string | null;
  google_postal_code: string | null;
  google_dob: string | null;
  synced_at: string | null;
  match_status: "pending" | "approved" | "rejected";
  match_score: number | null;
  matched_client_id: string | null;
  matched_client_name: string | null;
  matched_member_id: number | null;
  best_candidate_id: string | null;
  best_candidate_name: string | null;
  matched_insurance_company_id: number | null;
  matched_insurance_company_name: string | null;
}

export interface ContactMatchCandidate {
  customer_code: string;
  name: string;
  company_name: string | null;
  email: string | null;
  phone: string | null;
  customer_type: string | null;
  score: number;
  reasons: string[];
}

export interface SyncResult {
  created: number;
  updated: number;
  deleted: number;
  unlinked_members: number;
  total: number;
}

export interface SyncUpdateAppData {
  member_version?: number;
  account_version?: number;
  first_name: string | null;
  last_name: string | null;
  company_name: string | null;
  contact: string | null;
  dob: string | null;
  emails: { type: string; email: string }[];
  phones: { type: string; number: string }[];
  address1: string | null;
  city: string | null;
  province: string | null;
  postal_code: string | null;
}

export interface SyncUpdateGoogleData {
  given_name: string | null;
  family_name: string | null;
  organization: string | null;
  emails: { value: string; type: string }[];
  phones: { value: string; type: string }[];
  address1: string | null;
  city: string | null;
  province: string | null;
  postal_code: string | null;
}

export interface SyncUpdatePayload {
  update_app: boolean;
  update_google: boolean;
  app: SyncUpdateAppData;
  google: SyncUpdateGoogleData;
}

export interface SyncUpdateResult {
  app_updated: boolean;
  google_updated: boolean;
  contact: GoogleContact;
}

export const googleContactsApi = {
  sync() {
    return api.post<{ success: boolean; data: SyncResult }>("/google-contacts/sync");
  },

  list(params?: {
    status?: "pending" | "approved" | "rejected" | "all";
    search?: string;
    page?: number;
    per_page?: number;
    sort?: "name" | "match_score";
    order?: "asc" | "desc";
  }) {
    return api.get<{
      success: boolean;
      data: { contacts: GoogleContact[]; total: number; page: number; per_page: number };
    }>("/google-contacts/", { params });
  },

  getMatches(contactId: number) {
    return api.get<{ success: boolean; data: ContactMatchCandidate[] }>(
      `/google-contacts/${contactId}/matches`,
    );
  },

  approve(contactId: number, customerCode: string, memberId?: number) {
    return api.post<{ success: boolean; data: GoogleContact }>(
      `/google-contacts/${contactId}/approve`,
      { customer_code: customerCode, ...(memberId !== undefined ? { member_id: memberId } : {}) },
    );
  },

  reject(contactId: number) {
    return api.post<{ success: boolean; data: GoogleContact }>(
      `/google-contacts/${contactId}/reject`,
    );
  },

  reset(contactId: number) {
    return api.post<{ success: boolean; data: GoogleContact }>(
      `/google-contacts/${contactId}/reset`,
    );
  },

  remove(contactId: number) {
    return api.delete(`/google-contacts/${contactId}`);
  },

  syncUpdate(contactId: number, payload: SyncUpdatePayload) {
    return api.put<{ success: boolean; data: SyncUpdateResult }>(
      `/google-contacts/${contactId}/sync-update`,
      payload,
    );
  },

  byClient(customerCode: string) {
    return api.get<{
      success: boolean;
      data: (GoogleContact & {
        linked_member_id: number | null;
        linked_member_name: string | null;
      })[];
    }>(`/google-contacts/by-client/${customerCode}`);
  },

  /** Fetch the Google contact linked to a specific Member (global, not account-scoped). */
  byMember(memberId: number) {
    return api.get<{ success: boolean; data: GoogleContact | null }>(
      `/google-contacts/by-member/${memberId}`,
    );
  },

  /** Link a Google contact directly to a Member, independent of any single account. */
  linkMember(contactId: number, memberId: number) {
    return api.post<{ success: boolean; data: GoogleContact }>(
      `/google-contacts/${contactId}/link-member`,
      { member_id: memberId },
    );
  },

  /** Fetch the Google contact linked to a specific InsuranceCompany. */
  byCompany(companyId: number) {
    return api.get<{ success: boolean; data: GoogleContact | null }>(
      `/google-contacts/by-company/${companyId}`,
    );
  },

  /** Link a Google contact directly to an InsuranceCompany. */
  linkCompany(contactId: number, companyId: number) {
    return api.post<{ success: boolean; data: GoogleContact }>(
      `/google-contacts/${contactId}/link-company`,
      { company_id: companyId },
    );
  },

  /** Unlink a Google contact from its matched AccountMember; resets to pending. */
  unlink(contactId: number) {
    return api.post<{ success: boolean; data: GoogleContact }>(
      `/google-contacts/${contactId}/unlink`,
    );
  },

  /**
   * Create a new Google Contact via the People API and immediately link it to an
   * AccountMember. Throws on failure — caller should handle errors gracefully.
   */
  async createAndLink(payload: {
    member_id: number;
    given_name: string | null;
    family_name: string | null;
    phones: { value: string; type: string }[];
    emails: { value: string; type: string }[];
  }): Promise<GoogleContact> {
    const res = await api.post<{ success: boolean; data: GoogleContact }>(
      "/google-contacts/create-and-link",
      payload,
    );
    return res.data.data;
  },

  /**
   * Create a new Google Contact via the People API for an InsuranceCompany and
   * immediately link it. Throws on failure — caller should handle errors gracefully.
   */
  async createAndLinkCompany(payload: {
    company_id: number;
    phones: { value: string; type: string }[];
    emails: { value: string; type: string }[];
  }): Promise<GoogleContact> {
    const res = await api.post<{ success: boolean; data: GoogleContact }>(
      "/google-contacts/create-and-link-company",
      payload,
    );
    return res.data.data;
  },
};
