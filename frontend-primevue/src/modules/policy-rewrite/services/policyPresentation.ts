import type {
  PolicyRewriteTransaction,
  PolicyRewriteChangeTransaction,
  RewriteLifecycleTransaction,
} from "@/services/policyRewriteApi";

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
