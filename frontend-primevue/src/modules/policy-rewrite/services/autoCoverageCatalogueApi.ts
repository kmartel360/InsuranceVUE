import { api } from "@/services/api";

export type AutoCoverageCode =
  | "tpl"
  | "accident_benefits"
  | "dcpd"
  | "uninsured"
  | "all_perils"
  | "collision"
  | "comprehensive"
  | "specified_perils"
  | "loss_of_use"
  | "opcf27"
  | "opcf_44"
  | "opcf_5a"
  | "opcf_23a"
  | "opcf_43"
  | "opcf_28a"
  | "accident_forgiveness"
  | "conviction_protection"
  | "opcf48"
  | "opcf_19"
  | "opcf_19a"
  | "opcf_21a"
  | "opcf_21b"
  | "opcf_23b"
  | "opcf_25a"
  | "opcf_27b"
  | "opcf_30"
  | "opcf_40";

export type AutoBenefitCode =
  | "medical_rehab"
  | "additional_catastrophic"
  | "income_replacement"
  | "non_earner"
  | "caregiver"
  | "housekeeping"
  | "dependant_care"
  | "death"
  | "funeral"
  | "lost_education"
  | "visitors_expenses"
  | "personal_items"
  | "indexation";

export type AutoOwnership = "owned" | "leased" | "financed";

export interface CatalogueCoverageSelection {
  included: boolean;
  limit_amount: number | null;
  limit_basis: "fixed" | "liability" | null;
  deductible: number | null;
  duration_months: number | null;
}

export interface AutoCoverageDefinition {
  code: AutoCoverageCode;
  label: string;
  group: "core" | "physical_damage" | "endorsement" | "protection";
  required: boolean;
  limit_presets: number[];
  deductible_presets: number[];
  duration_month_presets: number[];
  aliases: string[];
  new_draft_selection: CatalogueCoverageSelection;
}

export interface AutoBenefitDefinition {
  code: AutoBenefitCode;
  label: string;
  required: boolean;
  options: Array<{
    code: string;
    label: string;
    amounts: Record<string, number>;
    condition: "catastrophic_only" | "impairment" | null;
  }>;
  new_draft_selection: {
    included: boolean;
    option_code: string;
  };
}

export interface AutoCoverageCatalogue {
  schema_version: 1;
  catalogue_version: string;
  jurisdiction: "ON";
  product: "private_passenger_auto" | "commercial_auto_irca";
  coverage_effective_date: string;
  ownership: AutoOwnership;
  rule_period: {
    id: "2016-06" | "2026-07";
    start_date: string;
    end_date_exclusive: string | null;
  };
  purpose: "new_quote_draft";
  editor_rollout: "quote_editors";
  coverages: AutoCoverageDefinition[];
  benefits: AutoBenefitDefinition[];
  rules: {
    all_perils_excludes: AutoCoverageCode[];
    mutually_exclusive: AutoCoverageCode[][];
    opcf49: {
      trigger: "dcpd_declined";
      excludes: AutoCoverageCode[];
      retain_deductibles: boolean;
      restore_physical_damage_automatically: boolean;
    };
    loss_of_use: {
      requires_any: AutoCoverageCode[];
      requires_included: AutoCoverageCode[];
      default_when_eligible: boolean;
      restore_previous_selection: boolean;
    };
    ownership_required: Record<"leased" | "financed", AutoCoverageCode[]>;
    duration_required_when_included: AutoCoverageCode[];
    derived_from_driver_assignments: AutoCoverageCode[];
    driver_assignment_roles: Array<"principal" | "occasional" | "excluded">;
    multiple_principal_vehicles_per_driver: boolean;
    family_protection_default_limit_basis: "liability";
  };
  preservation: {
    apply_defaults_to_existing: false;
    renewal_copies_recorded_selections: true;
    unknown_imported_values: "preserve_for_review";
    missing_extraction_means_declined: false;
    legacy_death_options: string[];
    carrier_availability: "not_determined_by_catalogue";
  };
  verification: {
    preset_authority: "broker_catalogue_not_universal_carrier_offering";
    pending: string[];
    computed_medical_upgrade_limits: false;
  };
  sources: Record<string, string>;
}

export const autoCoverageCatalogueApi = {
  async get(
    effectiveDate: string,
    ownership: AutoOwnership = "owned",
    commercial = false,
  ): Promise<AutoCoverageCatalogue> {
    const response = await api.get<{ success: boolean; data: AutoCoverageCatalogue }>(
      "/policy-rewrite/auto/coverage-catalogue",
      {
        params: {
          effective_date: effectiveDate,
          ownership,
          ...(commercial ? { commercial: true } : {}),
        },
      },
    );
    return response.data.data;
  },
};
