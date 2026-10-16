import { api } from "@/services/api";

export interface HomePolicyEndorsement {
  code: string;
  label: string;
  limit?: number | null;
  deductible?: number | null;
}

export interface HomePolicyDetail {
  id?: number;
  policy_id: number;
  policy_type: "homeowner" | "condo" | "tenant" | "";
  risk_address?: string | null;
  risk_city?: string | null;
  risk_province?: string | null;
  risk_postal_code?: string | null;
  year_built?: number | null;
  construction_type?: string | null;
  roof_type?: string | null;
  roof_year?: number | null;
  square_footage?: number | null;
  num_stories?: number | null;
  occupancy_type?: string | null;
  dwelling_limit?: number | null;
  detached_structures?: number | null;
  improvements_limit?: number | null;
  loss_assessment?: number | null;
  unit_owners_protection?: boolean | null;
  contents_limit?: number | null;
  contents_deductible?: number | null;
  liability_limit?: number | null;
  additional_living?: number | null;
  all_risk_contents?: boolean;
  all_peril_deductible?: number | null;
  mortgagee_name?: string | null;
  mortgagee_address?: string | null;
  endorsements?: HomePolicyEndorsement[];
  created_at?: string | null;
  updated_at?: string | null;
}

export interface HomePolicyInsured {
  id: number;
  member_id: number;
  name: string;
  role: string;
}

export interface HomePolicyRecord {
  policy: {
    id: number;
    policy_number: string;
    policy_status: string;
    issued_at: string | null;
    insurance_company: string | null;
    insurance_company_id: number | null;
    line_of_business: string | null;
    start_date: string | null;
    expiry_date: string | null;
    premium: number | null;
    client_customer_code: string;
    policy_insureds: HomePolicyInsured[];
    commission_agreement_id: number | null;
  };
  detail: HomePolicyDetail | null;
}

export const POLICY_TYPES = [
  { label: "Homeowner", value: "homeowner" },
  { label: "Condo", value: "condo" },
  { label: "Tenant", value: "tenant" },
];

export const CONSTRUCTION_TYPES = [
  { label: "Frame", value: "frame" },
  { label: "Brick", value: "brick" },
  { label: "Concrete", value: "concrete" },
  { label: "Stone", value: "stone" },
  { label: "Stucco", value: "stucco" },
];

export const ROOF_TYPES = [
  { label: "Asphalt Shingle", value: "asphalt_shingle" },
  { label: "Metal", value: "metal" },
  { label: "Flat / EPDM", value: "flat" },
  { label: "Clay Tile", value: "clay_tile" },
  { label: "Cedar Shake", value: "cedar_shake" },
];

export const OCCUPANCY_TYPES = [
  { label: "Owner Occupied", value: "owner_occupied" },
  { label: "Tenant Occupied", value: "tenant_occupied" },
  { label: "Seasonal / Vacant", value: "seasonal" },
];

export const DEDUCTIBLE_OPTIONS = [
  { label: "$500", value: 500 },
  { label: "$1,000", value: 1_000 },
  { label: "$1,500", value: 1_500 },
  { label: "$2,000", value: 2_000 },
  { label: "$2,500", value: 2_500 },
  { label: "$5,000", value: 5_000 },
];

export const COMMON_ENDORSEMENTS: {
  code: string;
  label: string;
  limitOptions?: number[];
  noLimitDeductible?: boolean;
}[] = [
  { code: "SEWER_BU", label: "Sewer Backup" },
  { code: "OVERLAND", label: "Overland Water" },
  { code: "GROUND_WATER", label: "Ground Water" },
  { code: "ABOVE_GROUND", label: "Above Ground Water Damage" },
  { code: "SERVICE_LINE", label: "Service Line Coverage", limitOptions: [10_000, 15_000, 20_000] },
  { code: "CLAIMS_FORGIVE", label: "Claims Forgiveness", noLimitDeductible: true },
];

export interface BindQuotePayload {
  insurance_company_id?: number | null;
  line_of_business_id?: number | null;
  commission_agreement_id?: number | null;
  billing_type?: string;
  premium?: number | null;
  start_date?: string;
  expiry_date?: string;
  transaction_date?: string;
  statement_month?: string;
  named_insured_ids?: number[];
  notes?: string;
}

export interface HomePolicyChangeLog {
  id: number;
  policy_id: number;
  effective_date: string;
  change_summary: Array<{ field: string; before: string; after: string }>;
  notes?: string | null;
  requested_by?: string | null;
  premium_change?: number | null;
  premium_type?: string | null;
  premium_notes?: string | null;
  change_document_id?: number | null;
  linked_policy_event_id?: number | null;
  created_at: string;
  before_state?: object;
  after_state?: object;
}

export interface CommitHomeChangePayload {
  after_state: Partial<HomePolicyDetail>;
  effective_date: string;
  notes?: string | undefined;
  requested_by?: string | undefined;
  premium_change?: number | null | undefined;
  premium_type?: string | null | undefined;
  premium_notes?: string | null | undefined;
}

export const homeApi = {
  get(policyId: number): Promise<HomePolicyRecord> {
    return api
      .get<{ success: boolean; data: HomePolicyRecord }>(`/home-policy/${policyId}`)
      .then((r) => r.data.data);
  },

  save(policyId: number, payload: Partial<HomePolicyDetail>): Promise<HomePolicyDetail> {
    return api
      .put<{ success: boolean; data: HomePolicyDetail }>(`/home-policy/${policyId}`, payload)
      .then((r) => r.data.data);
  },

  bindQuote(policyId: number, payload: BindQuotePayload): Promise<HomePolicyRecord["policy"]> {
    return api
      .post<{ success: boolean; data: HomePolicyRecord["policy"] }>(
        `/home-policy/${policyId}/bind`,
        payload,
      )
      .then((r) => r.data.data);
  },

  startChange(policyId: number): Promise<HomePolicyDetail> {
    return api
      .post<{ success: boolean; data: HomePolicyDetail }>(`/home-policy/${policyId}/changes/start`)
      .then((r) => r.data.data);
  },

  commitChange(policyId: number, payload: CommitHomeChangePayload): Promise<HomePolicyChangeLog> {
    return api
      .post<{ success: boolean; data: HomePolicyChangeLog }>(
        `/home-policy/${policyId}/changes/commit`,
        payload,
      )
      .then((r) => r.data.data);
  },

  listChanges(policyId: number): Promise<HomePolicyChangeLog[]> {
    return api
      .get<{ success: boolean; data: HomePolicyChangeLog[] }>(`/home-policy/${policyId}/changes`)
      .then((r) => r.data.data);
  },

  deleteChange(policyId: number, logId: number): Promise<void> {
    return api.delete(`/home-policy/${policyId}/changes/${logId}`).then(() => undefined);
  },

  patchChangeFinancials(
    policyId: number,
    logId: number,
    payload: {
      premium_change?: number | null;
      premium_type?: string | null;
      premium_notes?: string | null;
      linked_policy_event_id?: number | null;
    },
  ): Promise<HomePolicyChangeLog> {
    return api
      .patch<{ success: boolean; data: HomePolicyChangeLog }>(
        `/home-policy/${policyId}/changes/${logId}/financials`,
        payload,
      )
      .then((r) => r.data.data);
  },
};
