import type { PolicyRewriteQuote } from "@/services/policyRewriteApi";

export function personalAutoTerm(
  policy: Pick<PolicyRewriteQuote, "line_of_business_name" | "auto_contract"> & {
    line_of_business_segment?: string | null;
  },
) {
  return (
    policy.line_of_business_segment !== "commercial" &&
    !/commercial|fleet|garage|home/i.test(policy.line_of_business_name) &&
    !policy.auto_contract.vehicles.some((vehicle) => vehicle.is_commercial)
  );
}

export function autoTermEnd(start: string, months: 6 | 12): string {
  const parts = /^(\d{4})-(\d{2})-(\d{2})$/.exec(start);
  if (!parts) return "";
  const year = Number(parts[1]);
  const month = Number(parts[2]);
  const day = Number(parts[3]);
  const source = new Date(Date.UTC(year, month - 1, day));
  if (source.toISOString().slice(0, 10) !== start) return "";
  const lastDay = new Date(Date.UTC(year, month + months, 0));
  return new Date(
    Date.UTC(lastDay.getUTCFullYear(), lastDay.getUTCMonth(), Math.min(day, lastDay.getUTCDate())),
  )
    .toISOString()
    .slice(0, 10);
}
