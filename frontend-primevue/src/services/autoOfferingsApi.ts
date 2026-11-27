import { api } from "@/services/api";
import type { components } from "@/api/generated/schema";

export type AutoMarketSegment = components["schemas"]["AutoCarrierOfferingResponse"]["market_segment"];
export type AutoAbScope = components["schemas"]["AutoCarrierOfferingResponse"]["ab_scope"];
export type AutoOfferingAvailability = NonNullable<
  components["schemas"]["AutoCarrierOfferingItem"]["availability"]
>;
export type AutoOfferingGroup =
  components["schemas"]["AutoOfferingCatalogueDefinition"]["group"];
export type AutoOfferingScope = NonNullable<
  components["schemas"]["AutoCarrierOfferingItem"]["scope"]
>;
export type AutoLimitUnit = NonNullable<
  components["schemas"]["AutoCarrierOfferingItem"]["limit_unit"]
>;
export type AutoBundleKind = NonNullable<
  components["schemas"]["AutoCarrierBundle"]["bundle_kind"]
>;

export type NumericRange = components["schemas"]["NumericRange"];
export type AutoOfferingCatalogueDefinition =
  components["schemas"]["AutoOfferingCatalogueDefinition"];
export type AutoOfferingCatalogue = components["schemas"]["AutoOfferingCatalogueResponse"];
export type AutoCarrierOfferingItem = components["schemas"]["AutoCarrierOfferingItem"];
export type AutoCarrierBundleItem = components["schemas"]["AutoCarrierBundleItem"];
export type AutoCarrierBundle = components["schemas"]["AutoCarrierBundle"];
export type AutoCarrierOfferingProfile = components["schemas"]["AutoCarrierOfferingResponse"];
export type AutoCarrierOfferingUpsertPayload =
  components["schemas"]["AutoCarrierOfferingUpsertRequest"];

export const autoOfferingsApi = {
  async getCatalogue(): Promise<AutoOfferingCatalogue> {
    const res = await api.get<components["schemas"]["AutoOfferingCatalogueEnvelope"]>(
      "/auto-offerings/catalogue",
    );
    return res.data.data;
  },

  async getForCompany(companyId: number): Promise<AutoCarrierOfferingProfile> {
    const res = await api.get<components["schemas"]["AutoCarrierOfferingEnvelope"]>(
      `/insurance-companies/${companyId}/auto-offerings`,
    );
    return res.data.data;
  },

  async saveForCompany(
    companyId: number,
    payload: AutoCarrierOfferingUpsertPayload,
  ): Promise<AutoCarrierOfferingProfile> {
    const res = await api.put<components["schemas"]["AutoCarrierOfferingEnvelope"]>(
      `/insurance-companies/${companyId}/auto-offerings`,
      payload,
    );
    return res.data.data;
  },

  async applyPreset(companyId: number): Promise<AutoCarrierOfferingProfile> {
    const res = await api.post<components["schemas"]["AutoCarrierOfferingEnvelope"]>(
      `/insurance-companies/${companyId}/auto-offerings/apply-preset`,
    );
    return res.data.data;
  },
};
