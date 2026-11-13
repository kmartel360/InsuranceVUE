import type {
  PolicyRewriteTransaction,
  PolicyRewriteChangeTransaction,
  RewriteLifecycleTransaction,
  PolicyRewriteChange,
  RewriteCancellationHistory,
  PolicyRewriteRevision,
} from "@/services/policyRewriteApi";

export function currentIssuedRevision<TContract>(revisions: PolicyRewriteRevision<TContract>[]) {
  const issued =
    revisions.find(
      (row) => row.revision_type === "change_issue" && row.change_status === "issued",
    ) ?? revisions.find((row) => row.revision_type === "issue");
  if (!issued) return undefined;
  return (
    revisions
      .filter(
        (row) =>
          ["asset_baseline", "asset_edit"].includes(row.revision_type) &&
          (row.change_id ?? null) === (issued.change_id ?? null),
      )
      .sort((a, b) => b.quote_version - a.quote_version || b.id - a.id)[0] ?? issued
  );
}

export const transactionLabels: Record<string, string> = {
  NBS: "New Business",
  RWL: "Renewal",
  PCH: "Policy Change",
  PCH_REV: "Change Reversal",
  XLC: "Cancellation",
  XLC_REV: "Cancellation Withdrawal",
  PCH_VOID: "Change Void",
  PCH_RESTORE: "Change Restoration",
  ADJ: "Adjustment",
};
export type RecordedTransaction =
  | PolicyRewriteTransaction
  | PolicyRewriteChangeTransaction
  | RewriteLifecycleTransaction;
export interface TransactionRow {
  key: string;
  ledger: "opening" | "change" | "lifecycle";
  transaction: RecordedTransaction;
  recordedAt: string | null;
  notes: string | null;
}
export function buildTransactionRows(
  opening: {
    transaction: PolicyRewriteTransaction | null;
    issued_at: string | null;
    notes: string | null;
  },
  changes: PolicyRewriteChange<unknown>[],
  cancellations: Pick<RewriteCancellationHistory, "transactions" | "cancellations">,
): TransactionRow[] {
  const rows: TransactionRow[] = [];
  if (opening.transaction)
    rows.push({
      key: `opening-${opening.transaction.id}`,
      ledger: "opening",
      transaction: opening.transaction,
      recordedAt: opening.issued_at,
      notes: opening.notes,
    });
  for (const change of changes.filter((row) => row.status !== "draft")) {
    for (const transaction of change.transactions)
      rows.push({
        key: `change-${transaction.id}`,
        ledger: "change",
        transaction,
        recordedAt:
          transaction.transaction_type === "PCH_REV"
            ? change.reversed_at
            : change.bound_at || change.issued_at,
        notes: change.notes,
      });
  }
  for (const transaction of cancellations.transactions) {
    const cancellation = cancellations.cancellations.find(
      (row) => row.id === transaction.cancellation_id,
    );
    rows.push({
      key: `lifecycle-${transaction.id}`,
      ledger: "lifecycle",
      transaction,
      recordedAt:
        transaction.transaction_type === "XLC_REV" || transaction.transaction_type === "PCH_RESTORE"
          ? (cancellation?.restored_at ?? null)
          : (cancellation?.bound_at ?? null),
      notes: transaction.reason || cancellation?.reason || null,
    });
  }
  return rows.sort(
    (before, after) =>
      after.transaction.effective_date.localeCompare(before.transaction.effective_date) ||
      (after.recordedAt ?? "").localeCompare(before.recordedAt ?? "") ||
      after.transaction.id - before.transaction.id ||
      before.key.localeCompare(after.key),
  );
}
export function policyUiError(cause: unknown): string {
  const response = cause as {
    response?: { status?: number; data?: { message?: string; details?: Record<string, unknown> } };
  };
  if (response.response?.status === 409)
    return `${response.response.data?.message ?? "The policy changed or this action is no longer available."} Your inputs are retained. Close and reload the policy before reviewing again; nothing was retried.`;
  const detail = response.response?.data?.details;
  return [
    response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "The policy request failed."),
    ...(detail
      ? Object.entries(detail).map(
          ([key, value]) => `${key.replaceAll("_", " ")}: ${JSON.stringify(value)}`,
        )
      : []),
  ].join(" ");
}
export function torontoMinute(date = new Date()): string {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "America/Toronto",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(date);
  const get = (type: string) => parts.find((part) => part.type === type)!.value;
  return `${get("year")}-${get("month")}-${get("day")}T${get("hour")}:${get("minute")}`;
}
