import type { components } from "@/api/generated/schema";
import { api } from "@/services/api";
import type { ProspectAutoQuoteMemberCommand } from "@/services/prospectsApi";
import type {
  PolicyRewriteLineQuote,
  PolicyRewriteQuoteInput,
  PolicyRewriteQuoteOptions,
  RewriteAutoDriver,
  RewriteAutoVehicle,
} from "@/services/policyRewriteApi";
import type { RewriteHomeContract } from "@/modules/policy-rewrite/services/homeReferenceApi";

type ApiSchemas = components["schemas"];
type RewriteApiEnvelope<T> = Omit<ApiSchemas["RewriteEnvelope"], "data"> & { data: T };

export type ProspectImportContract =
  | { vehicles: RewriteAutoVehicle[]; drivers: Omit<RewriteAutoDriver, "member_id">[] }
  | RewriteHomeContract;

export interface RewriteProspectIntakePayload {
  coverage_type: "auto" | "home";
  existing_customer_code: string | null;
  account_name: string | null;
  members: ProspectAutoQuoteMemberCommand[];
  named_insured_key: string;
  driver_member_keys: string[];
  quote: Omit<PolicyRewriteQuoteInput<ProspectImportContract>, "named_insured_ids">;
}

export interface RewriteProspectIntakeResult {
  customer_code: string;
  account_name: string;
  quote: PolicyRewriteLineQuote;
}

export const rewriteProspectIntakeApi = {
  async getOptions(
    coverageType: "auto" | "home",
    startDate: string,
    existingCustomerCode?: string,
  ): Promise<PolicyRewriteQuoteOptions> {
    const response = await api.get<
      Omit<ApiSchemas["RewriteQuoteOptionsEnvelope"], "data"> & {
        data: PolicyRewriteQuoteOptions;
      }
    >("/policy-rewrite/prospects/quote-options", {
      params: {
        coverage_type: coverageType,
        start_date: startDate,
        ...(existingCustomerCode ? { existing_customer_code: existingCustomerCode } : {}),
      },
    });
    return response.data.data;
  },

  async importQuote(payload: RewriteProspectIntakePayload): Promise<RewriteProspectIntakeResult> {
    const response = await api.post<RewriteApiEnvelope<RewriteProspectIntakeResult>>(
      "/policy-rewrite/prospects/import-quote",
      payload,
    );
    return response.data.data;
  },
};
