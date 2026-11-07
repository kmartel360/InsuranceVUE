import { formatCurrency, formatDate } from "@/utils/formatters";

export function historyEffectiveDate(value: string | null | undefined): string {
  if (!value) return "-";
  const parts = /^(\d{4}-\d{2}-\d{2})[T ](\d{2}):(\d{2})/.exec(value);
  if (!parts) return formatDate(value);
  const hour = Number(parts[2]);
  return `${formatDate(parts[1])} ${hour % 12 || 12}:${parts[3]} ${hour >= 12 ? "PM" : "AM"}`;
}

export function historyAmount(value: string | number | null | undefined): string {
  return value == null ? "-" : formatCurrency(value);
}
