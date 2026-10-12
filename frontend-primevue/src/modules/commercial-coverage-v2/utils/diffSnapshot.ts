export interface DiffEntry {
  section: string;
  field: string;
  before: string;
  after: string;
}

function humanize(key: string): string {
  return key
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}

function fmtVal(val: unknown): string {
  if (val === null || val === undefined || val === "") return "—";
  if (typeof val === "boolean") return val ? "Yes" : "No";
  if (typeof val === "number") return val.toLocaleString();
  return String(val);
}

const CATEGORY_LABELS: Record<string, string> = {
  liability_data: "Liability",
  automobile_liability_data: "Automobile Liability",
  multi_peril_data: "Multi-Peril",
  business_interruption_data: "Business Interruption",
  equipment_breakdown_data: "Equipment Breakdown",
  crime_data: "Crime",
  cyber_data: "Cyber",
  legal_data: "Legal",
  custom_coverages: "Additional / Custom Coverages",
  business_information_data: "Business Information",
  operations_data: "Operations",
  insurance_history_data: "Insurance History",
  other_exposures_data: "Other Exposures",
  location_premises_data: "Location & Premises",
  additional_parties_data: "Additional Parties",
  declarations_data: "Declarations",
};

function diffFlat(
  section: string,
  before: Record<string, any> | undefined,
  after: Record<string, any> | undefined,
): DiffEntry[] {
  const out: DiffEntry[] = [];
  const keys = new Set([...Object.keys(before || {}), ...Object.keys(after || {})]);
  for (const key of keys) {
    const b = before?.[key];
    const a = after?.[key];
    if (JSON.stringify(b ?? null) === JSON.stringify(a ?? null)) continue;
    out.push({ section, field: humanize(key), before: fmtVal(b), after: fmtVal(a) });
  }
  return out;
}

function diffLocations(before: any[] | undefined, after: any[] | undefined): DiffEntry[] {
  const out: DiffEntry[] = [];
  const beforeList = before || [];
  const afterList = after || [];
  const beforeById = new Map(beforeList.filter((l) => l.id != null).map((l) => [l.id, l]));
  const afterById = new Map(afterList.filter((l) => l.id != null).map((l) => [l.id, l]));

  for (const [id, b] of beforeById) {
    const a = afterById.get(id);
    const label = b.address_line1 || `Location #${id}`;
    if (!a) {
      out.push({ section: "Locations", field: label, before: "Present", after: "Removed" });
      continue;
    }
    out.push(...diffFlat(`Location: ${label}`, b, a));
  }
  for (const a of afterList) {
    if (a.id == null || !beforeById.has(a.id)) {
      out.push({
        section: "Locations",
        field: a.address_line1 || "New Location",
        before: "—",
        after: "Added",
      });
    }
  }
  return out;
}

/** Client-side preview diff between two coverage snapshots (mirrors the backend's authoritative diff). */
export function diffSnapshots(before: Record<string, any>, after: Record<string, any>): DiffEntry[] {
  const out: DiffEntry[] = [];
  out.push(...diffFlat("Business Profile", before.business_profile, after.business_profile));
  for (const [key, label] of Object.entries(CATEGORY_LABELS)) {
    out.push(...diffFlat(label, before[key], after[key]));
  }
  out.push(...diffLocations(before.locations, after.locations));
  return out;
}
