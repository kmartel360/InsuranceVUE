import { api } from "@/services/api";
import type { Policy, PolicyEvent, PolicyInsured } from "@/services/accountsApi";

// Re-export policy types so consumers can import from a single place
export type { Policy, PolicyEvent, PolicyInsured } from "@/services/accountsApi";

export type PolicyUpdatePayload = Partial<
  Pick<
    Policy,
    | "policy_number"
    | "billing_type"
    | "insurance_company_id"
    | "line_of_business_id"
    | "start_date"
    | "expiry_date"
    | "branch_id"
    | "writing_user_id"
    | "servicing_user_id"
    | "commission_agreement_id"
    | "renewal_status"
    | "mailing_same_as_account"
    | "mailing_address1"
    | "mailing_address2"
    | "mailing_city"
    | "mailing_province"
    | "mailing_postal_code"
    | "risk_same_as_mailing"
    | "risk_address1"
    | "risk_address2"
    | "risk_city"
    | "risk_province"
    | "risk_postal_code"
  >
> & { version: number; premium?: number | null; commission_rate?: number | null };

export type PolicyEventUpdatePayload = Partial<
  Pick<
    PolicyEvent,
    | "policy_number"
    | "start_date"
    | "expiry_date"
    | "transaction_date"
    | "statement_month"
    | "notes"
  >
> & {
  version: number;
  premium?: number | null;
  commission_agreement_id?: number | null;
  member_ids?: number[];
};

export interface PolicyIssuePayload {
  version: number;
  commission_agreement_id?: number | null;
  transaction_date?: string | null;
  statement_month?: string | null;
  notes?: string | null;
}

export interface PolicyCreatePayload {
  client_customer_code: string;
  policy_number: string;
  line_of_business_id?: number | null;
  insurance_company_id?: number | null;
  start_date?: string | null;
  expiry_date?: string | null;
  premium?: number | null;
  billing_type?: string;
  commission_rate?: number | null;
  commission_agreement_id?: number | null;
  notes?: string | null;
  named_insured_ids?: number[];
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
}

// ─── API ──────────────────────────────────────────────────────────────────────

export const policiesApi = {
  delete(id: number, version: number): Promise<void> {
    return api.delete(`/policies/${id}`, { data: { version } }).then(() => undefined);
  },

  /** Fetches policy pages and preserves the existing array return contract. */
  list(
    params: {
      page?: number;
      per_page?: number;
      customer_code?: string;
      active?: boolean;
      is_prospect?: boolean;
    } = {},
  ): Promise<Policy[]> {
    const fetchPage = (page: number) =>
      api.get<
        | Policy[]
        | {
            data: Policy[];
            pagination?: { page: number; pages: number };
          }
      >("/policies", { params: { ...params, page, per_page: params.per_page ?? 100 } });

    return fetchPage(params.page ?? 1).then(async (response) => {
      if (Array.isArray(response.data)) return response.data;
      const policies = response.data.data ?? [];
      const pagination = response.data.pagination;
      if (!pagination) return policies;
      if (params.page != null) return policies;

      for (let page = pagination.page + 1; page <= pagination.pages; page++) {
        const nextPage = await fetchPage(page);
        if (Array.isArray(nextPage.data)) {
          policies.push(...nextPage.data);
        } else {
          policies.push(...(nextPage.data.data ?? []));
        }
      }
      return policies;
    });
  },

  get(policyId: number): Promise<Policy> {
    return api.get<Policy>(`/policies/${policyId}`).then((r) => r.data);
  },

  create(payload: PolicyCreatePayload): Promise<Policy> {
    return api.post<Policy>("/policies", payload).then((r) => r.data);
  },

  update(policyId: number, payload: PolicyUpdatePayload): Promise<Policy> {
    return api.put<Policy>(`/policies/${policyId}`, payload).then((r) => r.data);
  },

  /** Issue a quote (transition from quote → active policy). */
  issue(policyId: number, payload: PolicyIssuePayload): Promise<Policy> {
    return api
      .post<{ success: boolean; policy: Policy }>(`/policies/${policyId}/issue`, payload)
      .then((r) => r.data.policy);
  },

  /** Undo an accidental issue, restoring the policy to quote status (preserves data). */
  revertToQuote(policyId: number, version: number): Promise<Policy> {
    return api
      .post<{ success: boolean; policy: Policy }>(`/policies/${policyId}/revert-to-quote`, { version })
      .then((r) => r.data.policy);
  },

  /** Perform a policy action (cancel, reinstate, renew, reactivate, etc.). */
  action(
    policyId: number,
    payload: {
      action: string;
      version: number;
      effective_date?: string | null;
      transaction_date?: string | null;
      reason?: string | null;
      notes?: string | null | undefined;
      commission_rate?: number | null | undefined;
      commission_agreement_id?: number | null | undefined;
      premium?: number | null | undefined;
      statement_month?: string | null | undefined;
      policy_number?: string | null;
      start_date?: string | null;
      expiry_date?: string | null;
      term_type?: string | null;
      named_insured_ids?: number[];
    },
  ): Promise<{ policy: Policy; event?: PolicyEvent }> {
    return api
      .post<Policy & { created_event?: PolicyEvent }>(`/policies/${policyId}/actions`, payload)
      .then((r) => {
        const { created_event: event, ...policy } = r.data;
        return event ? { policy, event } : { policy };
      });
  },

  /** List named insureds on a policy. */
  getInsureds(policyId: number): Promise<PolicyInsured[]> {
    return api
      .get<{ success: boolean; data: PolicyInsured[] }>(`/policies/${policyId}/insureds`)
      .then((r) => r.data.data);
  },

  /** Replace the named insured list on a policy (full replace). */
  setInsureds(
    policyId: number,
    memberIds: number[],
    version: number,
  ): Promise<{ count: number; failed: { member_id: number; error: string }[] }> {
    return api
      .put<{ success: boolean; count: number; failed: { member_id: number; error: string }[] }>(
        `/policies/${policyId}/insureds`,
        { member_ids: memberIds, version },
      )
      .then((r) => ({ count: r.data.count, failed: r.data.failed }));
  },

  // ─── Policy Events ──────────────────────────────────────────────────────────

  listEvents(
    params: {
      policy_id?: number;
      per_page?: number;
      page?: number;
    } = {},
  ): Promise<PolicyEvent[]> {
    return api
      .get<{ data: PolicyEvent[] } | PolicyEvent[]>("/policy-events", { params })
      .then((r) => (Array.isArray(r.data) ? r.data : (r.data as { data: PolicyEvent[] }).data));
  },

  updateEvent(eventId: number, payload: PolicyEventUpdatePayload): Promise<PolicyEvent> {
    return api
      .put<{ event: PolicyEvent }>(`/policy-events/${eventId}`, payload)
      .then((r) => r.data.event);
  },

  deleteEvent(eventId: number, version: number): Promise<{ policy_deleted: boolean }> {
    return api
      .delete<{ policy_deleted: boolean }>(`/policy-events/${eventId}`, { data: { version } })
      .then((r) => r.data);
  },
};
