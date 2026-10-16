import { api } from "@/services/api";
import type { Policy, PolicyEvent, PolicyInsured } from "@/services/accountsApi";

// Re-export policy types so consumers can import from a single place
export type { Policy, PolicyEvent, PolicyInsured } from "@/services/accountsApi";

// ─── API ──────────────────────────────────────────────────────────────────────

export const policiesApi = {
  /** List all policies (global, cross-account). */
  list(
    params: {
      page?: number;
      per_page?: number;
      customer_code?: string;
      active?: boolean;
      is_prospect?: boolean;
    } = {},
  ): Promise<Policy[]> {
    return api
      .get<{ data: Policy[] }>("/policies", { params })
      .then((r) => r.data.data ?? (r.data as unknown as Policy[]));
  },

  get(policyId: number): Promise<Policy> {
    return api.get<Policy>(`/policies/${policyId}`).then((r) => r.data);
  },

  create(payload: {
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
    term_type?: string | null;
    is_renewal?: boolean;
    notes?: string | null;
  }): Promise<Policy> {
    return api.post<Policy>("/policies", payload).then((r) => r.data);
  },

  update(policyId: number, payload: Partial<Policy> & { version: number }): Promise<Policy> {
    return api.put<Policy>(`/policies/${policyId}`, payload).then((r) => r.data);
  },

  /** Issue a quote (transition from quote → active policy). */
  issue(
    policyId: number,
    payload: {
      insurance_company_id?: number | null;
      line_of_business_id?: number | null;
      start_date?: string | null;
      expiry_date?: string | null;
      premium?: number | null;
      commission_rate?: number | null;
      commission_agreement_id?: number | null;
      billing_type?: string;
      term_type?: string | null;
      is_renewal?: boolean;
    },
  ): Promise<Policy> {
    return api
      .post<{ success: boolean; data: Policy }>(`/policies/${policyId}/issue`, payload)
      .then((r) => r.data.data);
  },

  /** Undo an accidental issue, restoring the policy to quote status (preserves data). */
  revertToQuote(policyId: number): Promise<Policy> {
    return api
      .post<{ success: boolean; policy: Policy }>(`/policies/${policyId}/revert-to-quote`)
      .then((r) => r.data.policy);
  },

  /** Perform a policy action (cancel, reinstate, renew, reactivate, etc.). */
  action(
    policyId: number,
    payload: {
      action: string;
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
  ): Promise<{ count: number; failed: { member_id: number; error: string }[] }> {
    return api
      .put<{ success: boolean; count: number; failed: { member_id: number; error: string }[] }>(
        `/policies/${policyId}/insureds`,
        { member_ids: memberIds },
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

  updateEvent(
    eventId: number,
    payload: Partial<PolicyEvent> & {
      named_insured_ids?: number[];
    },
  ): Promise<PolicyEvent> {
    return api
      .put<PolicyEvent | { data: PolicyEvent }>(`/policy-events/${eventId}`, payload)
      .then((r) =>
        "data" in r.data ? (r.data as { data: PolicyEvent }).data : (r.data as PolicyEvent),
      );
  },

  deleteEvent(eventId: number): Promise<void> {
    return api.delete(`/policy-events/${eventId}`).then(() => undefined);
  },
};
