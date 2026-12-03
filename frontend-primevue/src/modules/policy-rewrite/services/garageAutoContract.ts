export type GarageBusinessType =
  | "automobile_dealer"
  | "repair_garage"
  | "service_station"
  | "storage_garage"
  | "parking_lot"
  | "other";

import type { AccidentBenefitsOptions } from "./autoEditor";

export type GarageLanguage = "english" | "french";
export type GarageMeridiem = "am" | "pm";
export type GarageMedRehabOption = "standard" | "130000" | "1000000";
export type GarageBenefitCondition = "catastrophic_only" | "an_impairment";
export type GarageSection5RatingBasis = "monthly_average" | "co_insurance" | "other";
export type GarageSection5Subsection = "5.1.2" | "5.1.3" | "5.1.4";

export interface GarageApplicationHeader {
  new_policy: boolean;
  replacing_policy_number: string | null;
  language_preferred: GarageLanguage | null;
  from_time: string | null;
  from_meridiem: GarageMeridiem | null;
  to_time: string | null;
}

export interface GarageLocation {
  location_id: string;
  address1: string | null;
  address2: string | null;
  city: string | null;
  province: string | null;
  postal_code: string | null;
  building: boolean;
  lot: boolean;
}

export interface GarageBusiness {
  business_types: GarageBusinessType[];
  description: string | null;
  estimated_total_payroll: number | null;
  full_time_employees: number | null;
  part_time_employees: number | null;
}

export interface GarageSection1Liability {
  included: boolean;
  inclusive_limit: number | null;
  bodily_injury_limit: number | null;
  bodily_injury_premium: number | null;
  property_damage_limit: number | null;
  property_damage_premium: number | null;
  advance_premium: number | null;
}

export interface GarageAccidentBenefitRow {
  included: boolean;
  limit: number | null;
  premium: number | null;
  advance_premium: number | null;
}

export interface GarageMedicalRehabBenefit {
  option: GarageMedRehabOption;
  limit: number | null;
  premium: number | null;
  advance_premium: number | null;
}

export interface GarageIncomeReplacementBenefit {
  included: boolean;
  weekly_limit: number | null;
  premium: number | null;
  advance_premium: number | null;
}

export interface GarageConditionalBenefitRow extends GarageAccidentBenefitRow {
  condition: GarageBenefitCondition | null;
}

export interface GarageSection2AccidentBenefits {
  standard_benefits_included: boolean;
  standard_advance_premium: number | null;
  medical_rehab_attendant_care: GarageMedicalRehabBenefit;
  optional_catastrophic_impairment: GarageAccidentBenefitRow;
  income_replacement: GarageIncomeReplacementBenefit;
  non_earner: GarageAccidentBenefitRow;
  caregiver: GarageConditionalBenefitRow;
  lost_educational_expenses: GarageAccidentBenefitRow;
  expenses_of_visitors: GarageAccidentBenefitRow;
  housekeeping_home_maintenance: GarageConditionalBenefitRow;
  damage_to_personal_items: GarageAccidentBenefitRow;
  death: GarageAccidentBenefitRow;
  funeral: GarageAccidentBenefitRow;
  dependant_care: GarageAccidentBenefitRow;
  indexation: GarageAccidentBenefitRow;
}

export interface GarageSection3UninsuredAuto {
  included: boolean;
  advance_premium: number | null;
}

export interface GarageSection4Dcpd {
  included: boolean;
  deductible: number | null;
  advance_premium: number | null;
}

export interface GarageSection5Collision {
  included: boolean;
  deductible: number | null;
  advance_premium: number | null;
}

export interface GarageSection5LocationCoverage {
  location_id: string;
  subsections_insured: GarageSection5Subsection[];
  limit_of_liability: number | null;
  deductible: number | null;
  advance_premium: number | null;
}

export interface GarageSection5OwnedAutos {
  collision_upset: GarageSection5Collision;
  rating_basis: GarageSection5RatingBasis | null;
  rating_basis_other: string | null;
  location_coverages: GarageSection5LocationCoverage[];
}

export interface GarageSection6Collision {
  included: boolean;
  limit_per_automobile: number | null;
  deductible: number | null;
  advance_premium: number | null;
}

export interface GarageSection6LocationCoverage {
  location_id: string;
  included: boolean;
  max_customers_automobiles: number | null;
  limit_any_one_occurrence: number | null;
  deductible: number | null;
  advance_premium: number | null;
}

export interface GarageSection6CustomersAutos {
  collision_upset: GarageSection6Collision;
  specified_perils_locations: GarageSection6LocationCoverage[];
}

export interface GarageEndorsements {
  oef_71_included: boolean;
  oef_77_included: boolean;
  oef_77_limit: number | null;
  oef_77_deductible: number | null;
  oef_77_advance_premium: number | null;
  oef_81_included: boolean | null;
  oef_81_same_as_section_1: boolean;
  oef_81_limit: number | null;
  oef_81_advance_premium: number | null;
}

export interface GarageLienholder {
  name: string | null;
  address: string | null;
  city: string | null;
  province: string | null;
  postal_code: string | null;
}

export interface GaragePremiumSummary {
  minimum_retained_premium: number | null;
  total_advance_premium: number | null;
}

export interface GaragePriorHistory {
  cancelled_declined_refused: boolean | null;
  insurer_name: string | null;
  policy_number: string | null;
  details: string | null;
}

export interface GarageLossRow {
  id: string;
  loss_date: string | null;
  bi_amount: number | null;
  pd_amount: number | null;
  ab_amount: number | null;
  dcpd_amount: number | null;
  ua_amount: number | null;
  coll_owned_amount: number | null;
  coll_customer_amount: number | null;
  comp_sp_owned_amount: number | null;
  comp_sp_customer_amount: number | null;
  details: string | null;
}

export interface GarageRecentAutoInsurance {
  insurer: string | null;
  policy_number: string | null;
  expiry_date: string | null;
}

export interface GarageRemarkRow {
  id: string;
  item_no: string | null;
  text: string | null;
}

export interface RewriteGarageAutoContract {
  schema_version: 1;
  application: GarageApplicationHeader;
  locations: GarageLocation[];
  business: GarageBusiness;
  section_1_liability: GarageSection1Liability;
  section_2_accident_benefits: GarageSection2AccidentBenefits;
  section_3_uninsured_auto: GarageSection3UninsuredAuto;
  section_4_dcpd: GarageSection4Dcpd;
  section_5_owned_automobiles: GarageSection5OwnedAutos;
  section_6_customers_automobiles: GarageSection6CustomersAutos;
  endorsements: GarageEndorsements;
  lienholder: GarageLienholder;
  premium_summary: GaragePremiumSummary;
  prior_insurance_history: GaragePriorHistory;
  losses: GarageLossRow[];
  recent_auto_insurance: GarageRecentAutoInsurance;
  remarks: GarageRemarkRow[];
}

export const GARAGE_BUSINESS_TYPE_OPTIONS: Array<{ value: GarageBusinessType; label: string }> = [
  { value: "automobile_dealer", label: "Automobile Dealer" },
  { value: "repair_garage", label: "Repair Garage" },
  { value: "service_station", label: "Service Station" },
  { value: "storage_garage", label: "Storage Garage" },
  { value: "parking_lot", label: "Parking Lot" },
  { value: "other", label: "Other Business" },
];

export const GARAGE_LIABILITY_LIMIT_PRESETS = [
  1_000_000,
  2_000_000,
  3_000_000,
  4_000_000,
  5_000_000,
  10_000_000,
] as const;

export const GARAGE_LIABILITY_LIMIT_OPTIONS = GARAGE_LIABILITY_LIMIT_PRESETS.map((value) => ({
  label: `$${value.toLocaleString("en-CA")}`,
  value,
}));

export const GARAGE_DEDUCTIBLE_PRESETS = [0, 500, 1_000, 1_500, 2_000, 2_500, 5_000] as const;

export const GARAGE_DEDUCTIBLE_OPTIONS = GARAGE_DEDUCTIBLE_PRESETS.map((value) => ({
  label: value === 0 ? "$0" : `$${value.toLocaleString("en-CA")}`,
  value,
}));

export const GARAGE_INCOME_REPLACEMENT_PRESETS = [400, 600, 800, 1_000] as const;

export const GARAGE_MED_REHAB_OPTIONS: Array<{ value: GarageMedRehabOption; label: string }> = [
  { value: "standard", label: "Standard ($65,000 / $1,000,000)" },
  { value: "130000", label: "Optional $130,000" },
  { value: "1000000", label: "Optional $1,000,000" },
];

export const GARAGE_BENEFIT_CONDITION_OPTIONS: Array<{
  value: GarageBenefitCondition;
  label: string;
}> = [
  { value: "catastrophic_only", label: "Catastrophic Only" },
  { value: "an_impairment", label: "An Impairment" },
];

export const GARAGE_SECTION_5_RATING_BASIS_OPTIONS: Array<{
  value: GarageSection5RatingBasis;
  label: string;
}> = [
  { value: "monthly_average", label: "Monthly Average Basis" },
  { value: "co_insurance", label: "Co-Insurance Basis" },
  { value: "other", label: "Other" },
];

export const GARAGE_SECTION_5_SUBSECTION_OPTIONS: Array<{
  value: GarageSection5Subsection;
  shortLabel: string;
  label: string;
}> = [
  {
    value: "5.1.2",
    shortLabel: "5.1.2 Comp.",
    label: "5.1.2 Comprehensive (excluding collision or upset and open lot theft)",
  },
  {
    value: "5.1.3",
    shortLabel: "5.1.3 Spec. Perils (excl. open lot)",
    label: "5.1.3 Specified Perils (excluding open lot theft)",
  },
  {
    value: "5.1.4",
    shortLabel: "5.1.4 Spec. Perils (excl. theft)",
    label: "5.1.4 Specified Perils (excluding theft)",
  },
];

let idCounter = 0;

export function newGarageRowId(prefix = "row"): string {
  if (typeof globalThis.crypto?.randomUUID === "function") {
    return globalThis.crypto.randomUUID();
  }
  idCounter += 1;
  return `${prefix}-${Date.now()}-${idCounter}`;
}

export function garageLocationLetter(index: number): string {
  if (index < 0) return "";
  let result = "";
  let current = index;
  while (true) {
    result = String.fromCharCode(65 + (current % 26)) + result;
    current = Math.floor(current / 26) - 1;
    if (current < 0) break;
  }
  return result;
}

export function defaultGarageLocation(locationId = newGarageRowId("loc")): GarageLocation {
  return {
    location_id: locationId,
    address1: null,
    address2: null,
    city: null,
    province: "ON",
    postal_code: null,
    building: false,
    lot: false,
  };
}

export function defaultSection5LocationCoverage(
  locationId: string,
): GarageSection5LocationCoverage {
  return {
    location_id: locationId,
    subsections_insured: [],
    limit_of_liability: null,
    deductible: null,
    advance_premium: null,
  };
}

export function defaultSection6LocationCoverage(
  locationId: string,
): GarageSection6LocationCoverage {
  return {
    location_id: locationId,
    included: false,
    max_customers_automobiles: null,
    limit_any_one_occurrence: null,
    deductible: null,
    advance_premium: null,
  };
}

function emptyBenefitRow(): GarageAccidentBenefitRow {
  return { included: false, limit: null, premium: null, advance_premium: null };
}

function emptyConditionalBenefitRow(): GarageConditionalBenefitRow {
  return {
    included: false,
    condition: null,
    limit: null,
    premium: null,
    advance_premium: null,
  };
}

export function defaultGarageLossRow(): GarageLossRow {
  return {
    id: newGarageRowId("loss"),
    loss_date: null,
    bi_amount: null,
    pd_amount: null,
    ab_amount: null,
    dcpd_amount: null,
    ua_amount: null,
    coll_owned_amount: null,
    coll_customer_amount: null,
    comp_sp_owned_amount: null,
    comp_sp_customer_amount: null,
    details: null,
  };
}

export function defaultGarageRemarkRow(text: string | null = null): GarageRemarkRow {
  return {
    id: newGarageRowId("remark"),
    item_no: null,
    text,
  };
}

export function defaultGarageAutoContract(): RewriteGarageAutoContract {
  const firstLoc = defaultGarageLocation();
  return {
    schema_version: 1,
    application: {
      new_policy: true,
      replacing_policy_number: null,
      language_preferred: "english",
      from_time: "12:01",
      from_meridiem: "am",
      to_time: "12:01 am",
    },
    locations: [firstLoc],
    business: {
      business_types: [],
      description: null,
      estimated_total_payroll: null,
      full_time_employees: null,
      part_time_employees: null,
    },
    section_1_liability: {
      included: true,
      inclusive_limit: 2_000_000,
      bodily_injury_limit: null,
      bodily_injury_premium: null,
      property_damage_limit: null,
      property_damage_premium: null,
      advance_premium: null,
    },
    section_2_accident_benefits: {
      standard_benefits_included: true,
      standard_advance_premium: null,
      medical_rehab_attendant_care: {
        option: "standard",
        limit: null,
        premium: null,
        advance_premium: null,
      },
      optional_catastrophic_impairment: emptyBenefitRow(),
      income_replacement: {
        included: false,
        weekly_limit: null,
        premium: null,
        advance_premium: null,
      },
      non_earner: emptyBenefitRow(),
      caregiver: emptyConditionalBenefitRow(),
      lost_educational_expenses: emptyBenefitRow(),
      expenses_of_visitors: emptyBenefitRow(),
      housekeeping_home_maintenance: emptyConditionalBenefitRow(),
      damage_to_personal_items: emptyBenefitRow(),
      death: emptyBenefitRow(),
      funeral: emptyBenefitRow(),
      dependant_care: emptyBenefitRow(),
      indexation: emptyBenefitRow(),
    },
    section_3_uninsured_auto: {
      included: true,
      advance_premium: null,
    },
    section_4_dcpd: {
      included: true,
      deductible: 0,
      advance_premium: null,
    },
    section_5_owned_automobiles: {
      collision_upset: { included: false, deductible: null, advance_premium: null },
      rating_basis: null,
      rating_basis_other: null,
      location_coverages: [defaultSection5LocationCoverage(firstLoc.location_id)],
    },
    section_6_customers_automobiles: {
      collision_upset: {
        included: false,
        limit_per_automobile: null,
        deductible: null,
        advance_premium: null,
      },
      specified_perils_locations: [defaultSection6LocationCoverage(firstLoc.location_id)],
    },
    endorsements: {
      oef_71_included: false,
      oef_77_included: false,
      oef_77_limit: null,
      oef_77_deductible: null,
      oef_77_advance_premium: null,
      oef_81_included: true,
      oef_81_same_as_section_1: true,
      oef_81_limit: null,
      oef_81_advance_premium: null,
    },
    lienholder: {
      name: null,
      address: null,
      city: null,
      province: null,
      postal_code: null,
    },
    premium_summary: {
      minimum_retained_premium: null,
      total_advance_premium: null,
    },
    prior_insurance_history: {
      cancelled_declined_refused: false,
      insurer_name: null,
      policy_number: null,
      details: null,
    },
    losses: [],
    recent_auto_insurance: {
      insurer: null,
      policy_number: null,
      expiry_date: null,
    },
    remarks: [],
  };
}

export function isGarageAutoContract(value: unknown): value is RewriteGarageAutoContract {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const record = value as Record<string, unknown>;
  return (
    record.schema_version === 1 &&
    typeof record.section_1_liability === "object" &&
    record.section_1_liability !== null &&
    typeof record.section_5_owned_automobiles === "object" &&
    record.section_5_owned_automobiles !== null &&
    typeof record.section_6_customers_automobiles === "object" &&
    record.section_6_customers_automobiles !== null
  );
}

export function normalizeGarageAutoContract(
  source?: Partial<RewriteGarageAutoContract> | null,
): RewriteGarageAutoContract {
  const base = defaultGarageAutoContract();
  if (!source) return base;
  const locations =
    Array.isArray(source.locations) && source.locations.length > 0
      ? source.locations.map((loc) => ({
          ...defaultGarageLocation(loc.location_id || newGarageRowId("loc")),
          ...loc,
        }))
      : base.locations;

  const sec5ById = new Map(
    (source.section_5_owned_automobiles?.location_coverages ?? []).map((row) => [
      row.location_id,
      row,
    ]),
  );
  const sec6ById = new Map(
    (source.section_6_customers_automobiles?.specified_perils_locations ?? []).map((row) => [
      row.location_id,
      row,
    ]),
  );

  const ab = source.section_2_accident_benefits;
  return {
    schema_version: 1,
    application: { ...base.application, ...source.application },
    locations,
    business: {
      ...base.business,
      ...source.business,
      business_types: [...(source.business?.business_types ?? [])],
    },
    section_1_liability: { ...base.section_1_liability, ...source.section_1_liability },
    section_2_accident_benefits: {
      ...base.section_2_accident_benefits,
      ...ab,
      medical_rehab_attendant_care: {
        ...base.section_2_accident_benefits.medical_rehab_attendant_care,
        ...ab?.medical_rehab_attendant_care,
      },
      optional_catastrophic_impairment: {
        ...base.section_2_accident_benefits.optional_catastrophic_impairment,
        ...ab?.optional_catastrophic_impairment,
      },
      income_replacement: {
        ...base.section_2_accident_benefits.income_replacement,
        ...ab?.income_replacement,
      },
      non_earner: { ...base.section_2_accident_benefits.non_earner, ...ab?.non_earner },
      caregiver: { ...base.section_2_accident_benefits.caregiver, ...ab?.caregiver },
      lost_educational_expenses: {
        ...base.section_2_accident_benefits.lost_educational_expenses,
        ...ab?.lost_educational_expenses,
      },
      expenses_of_visitors: {
        ...base.section_2_accident_benefits.expenses_of_visitors,
        ...ab?.expenses_of_visitors,
      },
      housekeeping_home_maintenance: {
        ...base.section_2_accident_benefits.housekeeping_home_maintenance,
        ...ab?.housekeeping_home_maintenance,
      },
      damage_to_personal_items: {
        ...base.section_2_accident_benefits.damage_to_personal_items,
        ...ab?.damage_to_personal_items,
      },
      death: { ...base.section_2_accident_benefits.death, ...ab?.death },
      funeral: { ...base.section_2_accident_benefits.funeral, ...ab?.funeral },
      dependant_care: {
        ...base.section_2_accident_benefits.dependant_care,
        ...ab?.dependant_care,
      },
      indexation: { ...base.section_2_accident_benefits.indexation, ...ab?.indexation },
    },
    section_3_uninsured_auto: {
      ...base.section_3_uninsured_auto,
      ...source.section_3_uninsured_auto,
    },
    section_4_dcpd: { ...base.section_4_dcpd, ...source.section_4_dcpd },
    section_5_owned_automobiles: {
      ...base.section_5_owned_automobiles,
      ...source.section_5_owned_automobiles,
      collision_upset: {
        ...base.section_5_owned_automobiles.collision_upset,
        ...source.section_5_owned_automobiles?.collision_upset,
      },
      location_coverages: locations.map((loc) => {
        const existing = sec5ById.get(loc.location_id);
        return existing
          ? {
              ...defaultSection5LocationCoverage(loc.location_id),
              ...existing,
              subsections_insured: [...(existing.subsections_insured ?? [])],
            }
          : defaultSection5LocationCoverage(loc.location_id);
      }),
    },
    section_6_customers_automobiles: {
      ...base.section_6_customers_automobiles,
      ...source.section_6_customers_automobiles,
      collision_upset: {
        ...base.section_6_customers_automobiles.collision_upset,
        ...source.section_6_customers_automobiles?.collision_upset,
      },
      specified_perils_locations: locations.map((loc) => {
        const existing = sec6ById.get(loc.location_id);
        return existing
          ? { ...defaultSection6LocationCoverage(loc.location_id), ...existing }
          : defaultSection6LocationCoverage(loc.location_id);
      }),
    },
    endorsements: { ...base.endorsements, ...source.endorsements },
    lienholder: { ...base.lienholder, ...source.lienholder },
    premium_summary: { ...base.premium_summary, ...source.premium_summary },
    prior_insurance_history: {
      ...base.prior_insurance_history,
      ...source.prior_insurance_history,
    },
    losses: (source.losses ?? []).map((row) => ({ ...defaultGarageLossRow(), ...row })),
    recent_auto_insurance: {
      ...base.recent_auto_insurance,
      ...source.recent_auto_insurance,
    },
    remarks: (source.remarks ?? []).map((row) => ({ ...defaultGarageRemarkRow(), ...row })),
  };
}

export function computeGarageAdvancePremiumSum(contract: RewriteGarageAutoContract): number | null {
  const ab = contract.section_2_accident_benefits;
  const values: Array<number | null | undefined> = [
    contract.section_1_liability.advance_premium,
    ab.standard_advance_premium,
    ab.medical_rehab_attendant_care.advance_premium,
    ab.optional_catastrophic_impairment.advance_premium,
    ab.income_replacement.advance_premium,
    ab.non_earner.advance_premium,
    ab.caregiver.advance_premium,
    ab.lost_educational_expenses.advance_premium,
    ab.expenses_of_visitors.advance_premium,
    ab.housekeeping_home_maintenance.advance_premium,
    ab.damage_to_personal_items.advance_premium,
    ab.death.advance_premium,
    ab.funeral.advance_premium,
    ab.dependant_care.advance_premium,
    ab.indexation.advance_premium,
    contract.section_3_uninsured_auto.advance_premium,
    contract.section_4_dcpd.advance_premium,
    contract.section_5_owned_automobiles.collision_upset.advance_premium,
    ...contract.section_5_owned_automobiles.location_coverages.map((row) => row.advance_premium),
    contract.section_6_customers_automobiles.collision_upset.advance_premium,
    ...contract.section_6_customers_automobiles.specified_perils_locations.map(
      (row) => row.advance_premium,
    ),
    contract.endorsements.oef_77_advance_premium,
    contract.endorsements.oef_81_advance_premium,
  ];
  const present = values.filter((val): val is number => typeof val === "number" && Number.isFinite(val));
  if (present.length === 0) return null;
  return Math.round(present.reduce((sum, val) => sum + val, 0) * 100) / 100;
}

export function garageAbToAutoOptions(ab: GarageSection2AccidentBenefits): AccidentBenefitsOptions {
  const medOpt = ab.medical_rehab_attendant_care.option;
  const med_rehab_upgrade: AccidentBenefitsOptions["med_rehab_upgrade"] =
    medOpt === "130000" ? "130k" : medOpt === "1000000" ? "1m" : "none";

  const wk = ab.income_replacement.weekly_limit;
  const income_replacement: AccidentBenefitsOptions["income_replacement"] =
    !ab.income_replacement.included
      ? "none"
      : wk === 600 || wk === 800 || wk === 1000
        ? (String(wk) as "600" | "800" | "1000")
        : "400";

  const caregiver_condition: AccidentBenefitsOptions["caregiver_condition"] = !ab.caregiver.included
    ? null
    : ab.caregiver.condition === "an_impairment"
      ? "impairment"
      : "catastrophic_only";

  const housekeeping_condition: AccidentBenefitsOptions["housekeeping_condition"] =
    !ab.housekeeping_home_maintenance.included
      ? null
      : ab.housekeeping_home_maintenance.condition === "an_impairment"
        ? "impairment"
        : "catastrophic_only";

  const death_benefit: AccidentBenefitsOptions["death_benefit"] = !ab.death.included
    ? "none"
    : ab.death.limit === 50_000
      ? "50k_20k"
      : "25k_10k";

  const funeral: AccidentBenefitsOptions["funeral"] = !ab.funeral.included
    ? "none"
    : ab.funeral.limit === 8_000
      ? "8000"
      : "6000";

  return {
    med_rehab_upgrade,
    med_rehab_catastrophic: Boolean(ab.optional_catastrophic_impairment.included),
    income_replacement,
    non_earner: ab.non_earner.included ? "185" : "none",
    caregiver: ab.caregiver.included ? "250_50" : "none",
    caregiver_condition,
    lost_education: ab.lost_educational_expenses.included ? "15k" : "none",
    visitors_expenses: Boolean(ab.expenses_of_visitors.included),
    housekeeping: ab.housekeeping_home_maintenance.included ? "100" : "none",
    housekeeping_condition,
    personal_items: Boolean(ab.damage_to_personal_items.included),
    death_benefit,
    funeral,
    dependant_care: ab.dependant_care.included ? "150" : "none",
    indexation: Boolean(ab.indexation.included),
    opcf48: false,
  };
}

export function applyAutoOptionsToGarageAb(
  ab: GarageSection2AccidentBenefits,
  options: AccidentBenefitsOptions,
): void {
  const clearUncheckedPremiums = (row: {
    included?: boolean;
    premium: number | null;
    advance_premium: number | null;
  }) => {
    row.premium = null;
    row.advance_premium = null;
  };

  if (options.med_rehab_upgrade === "130k") {
    ab.medical_rehab_attendant_care.option = "130000";
    ab.medical_rehab_attendant_care.limit = 130_000;
  } else if (options.med_rehab_upgrade === "1m") {
    ab.medical_rehab_attendant_care.option = "1000000";
    ab.medical_rehab_attendant_care.limit = 1_000_000;
  } else {
    ab.medical_rehab_attendant_care.option = "standard";
    ab.medical_rehab_attendant_care.limit = null;
    clearUncheckedPremiums(ab.medical_rehab_attendant_care);
  }

  ab.optional_catastrophic_impairment.included = Boolean(options.med_rehab_catastrophic);
  ab.optional_catastrophic_impairment.limit = options.med_rehab_catastrophic ? 1_000_000 : null;
  if (!ab.optional_catastrophic_impairment.included) {
    clearUncheckedPremiums(ab.optional_catastrophic_impairment);
  }

  ab.income_replacement.included = options.income_replacement !== "none";
  ab.income_replacement.weekly_limit =
    options.income_replacement !== "none" ? Number(options.income_replacement) : null;
  if (!ab.income_replacement.included) clearUncheckedPremiums(ab.income_replacement);

  ab.non_earner.included = options.non_earner !== "none";
  ab.non_earner.limit = options.non_earner !== "none" ? 185 : null;
  if (!ab.non_earner.included) clearUncheckedPremiums(ab.non_earner);

  ab.caregiver.included = options.caregiver !== "none";
  ab.caregiver.condition =
    options.caregiver === "none"
      ? null
      : options.caregiver_condition === "impairment"
        ? "an_impairment"
        : "catastrophic_only";
  ab.caregiver.limit = options.caregiver !== "none" ? 250 : null;
  if (!ab.caregiver.included) clearUncheckedPremiums(ab.caregiver);

  ab.lost_educational_expenses.included = options.lost_education !== "none";
  ab.lost_educational_expenses.limit = options.lost_education !== "none" ? 15_000 : null;
  if (!ab.lost_educational_expenses.included) clearUncheckedPremiums(ab.lost_educational_expenses);

  ab.expenses_of_visitors.included = Boolean(options.visitors_expenses);
  if (!ab.expenses_of_visitors.included) clearUncheckedPremiums(ab.expenses_of_visitors);

  ab.housekeeping_home_maintenance.included = options.housekeeping !== "none";
  ab.housekeeping_home_maintenance.condition =
    options.housekeeping === "none"
      ? null
      : options.housekeeping_condition === "impairment"
        ? "an_impairment"
        : "catastrophic_only";
  ab.housekeeping_home_maintenance.limit = options.housekeeping !== "none" ? 100 : null;
  if (!ab.housekeeping_home_maintenance.included) {
    clearUncheckedPremiums(ab.housekeeping_home_maintenance);
  }

  ab.damage_to_personal_items.included = Boolean(options.personal_items);
  if (!ab.damage_to_personal_items.included) clearUncheckedPremiums(ab.damage_to_personal_items);

  ab.death.included = options.death_benefit !== "none";
  ab.death.limit =
    options.death_benefit === "none"
      ? null
      : options.death_benefit === "50k_20k" || options.death_benefit === "50k_10k"
        ? 50_000
        : 25_000;
  if (!ab.death.included) clearUncheckedPremiums(ab.death);

  ab.funeral.included = options.funeral !== "none";
  ab.funeral.limit = options.funeral === "none" ? null : Number(options.funeral);
  if (!ab.funeral.included) clearUncheckedPremiums(ab.funeral);

  ab.dependant_care.included = options.dependant_care !== "none";
  ab.dependant_care.limit = options.dependant_care !== "none" ? 150 : null;
  if (!ab.dependant_care.included) clearUncheckedPremiums(ab.dependant_care);

  ab.indexation.included = Boolean(options.indexation);
  if (!ab.indexation.included) clearUncheckedPremiums(ab.indexation);
}
