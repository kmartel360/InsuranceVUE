import type { PolicyRewriteLineQuote } from "@/services/policyRewriteApi";

export interface RenewalPolicyCandidate {
  id: number;
  status?: "quote" | "issued" | "withdrawn" | null | undefined;
  recorded_status?: "quote" | "issued" | "withdrawn" | "cancelled" | null | undefined;
  is_historical_stub?: boolean | null | undefined;
  writing_user_id?: number | null | undefined;
}

export interface RenewalEligibilityOptions {
  /** Peer policies on the same account (used to detect an already-issued successor term). */
  policies?: Array<Pick<PolicyRewriteLineQuote, "renewal_of_id" | "status">>;
  /** Explicit flag when the caller already checked for an issued renewal term. */
  hasIssuedRenewal?: boolean;
  /** Explicit flag when the caller already checked cancellation history. */
  cancelled?: boolean;
}

/**
 * Shared renewal eligibility rule across all policy-rewrite lines of business
 * (Auto, Home, Commercial, Form, Template).
 */
export function canRenewPolicy(
  policy: RenewalPolicyCandidate | null | undefined,
  options: RenewalEligibilityOptions = {},
): boolean {
  if (!policy) return false;
  if (policy.is_historical_stub) return false;
  if (policy.status != null && policy.status !== "issued") return false;
  if (policy.recorded_status === "cancelled" || options.cancelled) return false;
  if (options.hasIssuedRenewal) return false;
  if (
    options.policies?.some(
      (candidate) =>
        candidate.renewal_of_id === policy.id &&
        (candidate.status == null || candidate.status === "issued"),
    )
  ) {
    return false;
  }
  return true;
}

interface AuthPermissionLike {
  user?: { id?: number | null } | null;
  canManageOwned?: (permissionKey: string, writingUserId?: number | null) => boolean;
  hasPermission?: (permissionKey: string) => boolean;
}

/**
 * Checks whether the current user can perform policy write actions (such as renewing)
 * for a given policy/account owner, matching the RBAC check on Account Detail.
 */
export function canWritePolicy(
  authStore: AuthPermissionLike | null | undefined,
  writingUserId?: number | null,
  accountOwnerId?: number | null,
): boolean {
  if (!authStore) return true;
  const effectiveOwner = writingUserId ?? accountOwnerId ?? null;
  if (typeof authStore.canManageOwned === "function") {
    return (
      authStore.canManageOwned("policies.write", effectiveOwner) ||
      (accountOwnerId != null && authStore.user?.id === accountOwnerId)
    );
  }
  if (
    (effectiveOwner != null && authStore.user?.id === effectiveOwner) ||
    (accountOwnerId != null && authStore.user?.id === accountOwnerId)
  ) {
    return true;
  }
  return typeof authStore.hasPermission === "function"
    ? authStore.hasPermission("policies.write")
    : true;
}
