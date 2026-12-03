import { api } from "@/services/api";

export type RewriteHomePolicyType = "homeowner" | "condo" | "tenant";

export interface RewriteHomeProperty {
  risk_address: string | null;
  risk_city: string | null;
  risk_province: string | null;
  risk_postal_code: string | null;
  year_built: number | null;
  construction_type: string | null;
  roof_type: string | null;
  roof_year: number | null;
  square_footage: number | null;
  num_stories: number | null;
  num_full_baths: number | null;
  num_half_baths: number | null;
  occupancy_type: string | null;
  structure_type: string | null;
  dwelling_occupied_since: string | null;
  mortgage_count: number | null;
  family_count: number | null;
  number_of_units: number | null;
  in_law_suite: boolean | null;
  basement_present: boolean | null;
  garage_type: string | null;
  garage_spaces: number | null;
  basement_area_sqft: number | null;
  finished_basement_percent: number | null;
  metres_to_hydrant: number | null;
  kilometres_to_firehall: number | null;
  coverage_type: string | null;
  single_limit: boolean | null;
  replacement_cost_guaranteed: boolean | null;
  dwelling_limit: number | null;
  detached_structures: number | null;
  improvements_limit: number | null;
  loss_assessment: number | null;
  unit_owners_protection: boolean | null;
  contents_limit: number | null;
  contents_deductible: number | null;
  additional_living: number | null;
  liability_limit: number | null;
  base_deductible: number | null;
  water_damage_deductible: number | null;
  all_risk_contents: boolean | null;
  all_peril_deductible: number | null;
}

export interface RewriteHomeContract {
  schema_version: 2;
  locations: RewriteHomeLocation[];
}

export interface RewriteHomeUnrecordedContract {
  schema_version?: 2;
  locations: [];
}

export function isUnrecordedRewriteHomeContract(
  value: unknown,
): value is RewriteHomeUnrecordedContract {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const contract = value as Record<string, unknown>;
  return (
    (contract.schema_version === undefined || contract.schema_version === 2) &&
    Array.isArray(contract.locations) &&
    contract.locations.length === 0 &&
    Object.keys(contract).every((key) => key === "locations" || key === "schema_version")
  );
}

export interface RewriteHomeLocation {
  location_id: string;
  policy_type: RewriteHomePolicyType;
  property: RewriteHomeProperty;
  coverages: RewriteHomeCoverage[];
  mortgages?: RewriteHomeMortgage[];
}

export interface RewriteHomeMortgage {
  name: string;
  address: string | null;
  city: string | null;
  province: string | null;
  postal_code: string | null;
}

export interface RewriteHomeLegacyContract {
  schema_version: 1;
  policy_type: RewriteHomePolicyType;
  property: RewriteHomeProperty;
  coverages: RewriteHomeCoverage[];
  mortgages?: RewriteHomeMortgage[];
}

export interface RewriteHomeCoverage {
  code: string;
  label: string;
  status: "included" | "unavailable" | "unknown";
  limit_amount: number | null;
  deductible: number | null;
  premium: number | null;
  source_pages: number[];
  notes?: string | null;
}

export interface RewriteHomeQuotePreview {
  schema_version: number;
  line_of_business: "home";
  policy_type: RewriteHomePolicyType | null;
  property: RewriteHomeProperty;
  term: { effective_date: string | null; expiry_date: string | null };
  carrier: string | null;
  premium: { annual: number | null; tax: number | null; total: number | null };
  coverages: RewriteHomeCoverage[];
  warnings: string[];
  metadata: {
    parser_version: number;
    pages: Array<{
      number: number;
      method: "text" | "ocr";
      text_chars: number;
      ocr_confidence?: number | null;
    }>;
  };
}

export interface RewriteHomeCatalogueItem {
  key?: string;
  code?: string;
  source_code?: string;
  label: string;
  kind?: string;
  applies_to?: RewriteHomePolicyType[];
  required?: boolean;
  options?: string[];
  values?: number[];
  empty_label?: string;
  limit_presets?: number[];
  suggested_limits?: number[];
  value_fields?: string[];
}

export interface RewriteHomeCoverageCatalogue {
  schema_version: number;
  policy_types: Array<{ value: RewriteHomePolicyType; label: string }>;
  selected_policy_type: RewriteHomePolicyType | null;
  property_fields: RewriteHomeCatalogueItem[];
  policy_fields: RewriteHomeCatalogueItem[];
  coverages: RewriteHomeCatalogueItem[];
  endorsements: RewriteHomeCatalogueItem[];
}

export function normalizeRewriteHomeContract(value: unknown): RewriteHomeContract {
  if (isUnrecordedRewriteHomeContract(value)) return { schema_version: 2, locations: [] };
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new Error("The saved Home contract is invalid.");
  }
  const contract = value as Record<string, unknown>;
  if (
    contract.schema_version === 1 &&
    isPolicyType(contract.policy_type) &&
    isProperty(contract.property) &&
    Array.isArray(contract.coverages) &&
    contract.coverages.every(isHomeCoverage) &&
    (contract.mortgages === undefined ||
      (Array.isArray(contract.mortgages) && contract.mortgages.every(isHomeMortgage)))
  ) {
    return {
      schema_version: 2,
      locations: [
        {
          location_id: "location-1",
          policy_type: contract.policy_type,
          property: contract.property,
          coverages: contract.coverages,
          mortgages: Array.isArray(contract.mortgages) ? contract.mortgages : [],
        },
      ],
    };
  }
  if (contract.schema_version === 2 && Array.isArray(contract.locations)) {
    const locations = contract.locations;
    if (locations.length > 0 && locations.every(isHomeLocation)) {
      return {
        schema_version: 2,
        locations: locations.map((location) => ({
          ...location,
          mortgages: location.mortgages ?? [],
        })),
      };
    }
  }
  throw new Error("The saved Home contract is invalid.");
}

function isPolicyType(value: unknown): value is RewriteHomePolicyType {
  return value === "homeowner" || value === "condo" || value === "tenant";
}

function isProperty(value: unknown): value is RewriteHomeProperty {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isHomeLocation(value: unknown): value is RewriteHomeLocation {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const location = value as Record<string, unknown>;
  return (
    typeof location.location_id === "string" &&
    isPolicyType(location.policy_type) &&
    isProperty(location.property) &&
    Array.isArray(location.coverages) &&
    location.coverages.every(isHomeCoverage) &&
    (location.mortgages === undefined ||
      (Array.isArray(location.mortgages) && location.mortgages.every(isHomeMortgage)))
  );
}

function isHomeMortgage(value: unknown): value is RewriteHomeMortgage {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const mortgage = value as Record<string, unknown>;
  return (
    typeof mortgage.name === "string" &&
    ["address", "city", "province", "postal_code"].every(
      (key) => mortgage[key] === null || typeof mortgage[key] === "string",
    )
  );
}

function isHomeCoverage(value: unknown): value is RewriteHomeCoverage {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const coverage = value as Record<string, unknown>;
  return (
    typeof coverage.code === "string" &&
    typeof coverage.label === "string" &&
    (coverage.status === "included" ||
      coverage.status === "unavailable" ||
      coverage.status === "unknown") &&
    Array.isArray(coverage.source_pages) &&
    coverage.source_pages.every((page) => typeof page === "number")
  );
}

type ApiEnvelope<T> = { success: boolean; data: T };

/** Read-only reference endpoints for the isolated Home rewrite workflow. */
export const homeReferenceApi = {
  async parseQuote(file: File): Promise<RewriteHomeQuotePreview> {
    const form = new FormData();
    form.append("file", file);
    const response = await api.post<ApiEnvelope<RewriteHomeQuotePreview>>(
      "/policy-rewrite/home/parse-quote",
      form,
      { headers: { "Content-Type": "multipart/form-data" } },
    );
    return response.data.data;
  },

  async getCoverageCatalogue(
    policyType?: RewriteHomePolicyType,
  ): Promise<RewriteHomeCoverageCatalogue> {
    const response = await api.get<ApiEnvelope<RewriteHomeCoverageCatalogue>>(
      "/policy-rewrite/home/coverage-catalogue",
      { params: policyType ? { policy_type: policyType } : undefined },
    );
    return response.data.data;
  },
};
