import { fmtDate } from "@/utils/datetime";

export function formatDate(val: string | null | undefined): string {
  return fmtDate(val);
}

export function formatCurrency(val: string | number | null | undefined): string {
  if (val == null || val === "") return "—";
  const n = Number(val);
  if (isNaN(n)) return "—";
  return new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD" }).format(n);
}
