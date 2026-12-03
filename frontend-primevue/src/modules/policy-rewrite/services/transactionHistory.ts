import { fmtDateTime } from "@/utils/datetime";
import { formatCurrency, formatDate } from "@/utils/formatters";

export function historyEffectiveDate(value: string | null | undefined): string {
  if (!value) return "-";
  const trimmed = value.trim();
  if (/(?:[zZ]|[+-]\d{2}:?\d{2})$/.test(trimmed)) {
    return fmtDateTime(trimmed);
  }
  const parts = /^(\d{4}-\d{2}-\d{2})[T ](\d{2}):(\d{2})/.exec(trimmed);
  if (!parts) return formatDate(trimmed);
  const hour = Number(parts[2]);
  return `${formatDate(parts[1])} ${hour % 12 || 12}:${parts[3]} ${hour >= 12 ? "PM" : "AM"}`;
}

export function historyAmount(value: string | number | null | undefined): string {
  return value == null ? "-" : formatCurrency(value);
}
