function hasCommercialVehicle(contractData: unknown) {
  if (
    typeof contractData !== "object" ||
    contractData === null ||
    !("vehicles" in contractData) ||
    !Array.isArray(contractData.vehicles)
  )
    return false;
  return contractData.vehicles.some(
    (vehicle) =>
      typeof vehicle === "object" &&
      vehicle !== null &&
      "is_commercial" in vehicle &&
      Boolean(vehicle.is_commercial),
  );
}

export function personalAutoTerm(policy: {
  coverage_type?: string;
  line_of_business_name: string;
  line_of_business_segment?: string | null;
  contract_data: unknown;
}) {
  return (
    (!policy.coverage_type || policy.coverage_type === "auto") &&
    policy.line_of_business_segment !== "commercial" &&
    !/commercial|fleet|garage|home/i.test(policy.line_of_business_name) &&
    !hasCommercialVehicle(policy.contract_data)
  );
}

export function termEnd(start: string, months: number): string {
  if (!Number.isSafeInteger(months) || months < 1) return "";
  const parts = /^(\d{4})-(\d{2})-(\d{2})$/.exec(start);
  if (!parts) return "";
  const year = Number(parts[1]);
  const month = Number(parts[2]);
  const day = Number(parts[3]);
  const source = new Date(Date.UTC(year, month - 1, day));
  if (source.toISOString().slice(0, 10) !== start) return "";
  const lastDay = new Date(Date.UTC(year, month + months, 0));
  if (Number.isNaN(lastDay.getTime())) return "";
  return new Date(
    Date.UTC(lastDay.getUTCFullYear(), lastDay.getUTCMonth(), Math.min(day, lastDay.getUTCDate())),
  )
    .toISOString()
    .slice(0, 10);
}

export function autoTermEnd(start: string, months: 6 | 12): string {
  return termEnd(start, months);
}
