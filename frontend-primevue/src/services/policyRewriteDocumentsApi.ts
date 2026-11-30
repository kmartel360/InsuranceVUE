import type { components } from "@/api/generated/schema";
import { api } from "@/services/api";
import { documentsApi } from "@/services/documentsApi";

// ─── Vocabulary ──────────────────────────────────────────────────────────────

export const REWRITE_DOCUMENT_PURPOSES = [
  { value: "declarations", label: "Declarations" },
  { value: "change_letter", label: "Change letter" },
  { value: "cancellation_letter", label: "Cancellation letter" },
  { value: "renewal_letter", label: "Renewal letter" },
  { value: "pink_card", label: "Pink card" },
  { value: "certificate", label: "Certificate" },
  { value: "insurer_form", label: "Insurer form" },
  { value: "other", label: "Other" },
] as const;

export type RewriteDocumentPurpose = (typeof REWRITE_DOCUMENT_PURPOSES)[number]["value"];

export const REWRITE_DOCUMENT_CONTRACT_TYPES = [
  { value: "commercial", label: "Commercial (prebuilt)" },
  { value: "auto", label: "Auto (prebuilt)" },
  { value: "home", label: "Home (prebuilt)" },
  { value: "garage_auto", label: "Garage Auto (prebuilt)" },
  { value: "form", label: "Forms" },
  { value: "template", label: "Legacy coverage-template lines" },
] as const;

export type RewriteDocumentContractType = (typeof REWRITE_DOCUMENT_CONTRACT_TYPES)[number]["value"];

export type RewriteDocumentFileType = "docx" | "pdf_form";
export type RewriteDocumentSelectionType = "policy" | "vehicle" | "location";
export const REWRITE_DOCUMENT_SELECTION_TYPES = [
  { value: "policy", label: "Whole policy / application" },
  { value: "vehicle", label: "Selected vehicle" },
  { value: "location", label: "Selected location" },
] as const;
export type RewriteDocumentInputType =
  | "text"
  | "date"
  | "number"
  | "checkbox"
  | "entity"
  | "choice";

export const REWRITE_DOCUMENT_INPUT_TYPES: { value: RewriteDocumentInputType; label: string }[] = [
  { value: "text", label: "Text" },
  { value: "date", label: "Date" },
  { value: "number", label: "Number" },
  { value: "checkbox", label: "Checkbox" },
  { value: "entity", label: "Contact" },
  { value: "choice", label: "Choice" },
];

// ─── Types ───────────────────────────────────────────────────────────────────

/** A one-off value typed into the generation dialog. It is never saved. */
export interface RewriteDocumentInputField {
  key: string;
  label: string;
  type: RewriteDocumentInputType;
  required: boolean;
  /** Masks the value in the dialog. */
  sensitive: boolean;
  /** Only `entity` inputs name a contact source. */
  entity_type: "additional_interest" | null;
  multiple: boolean;
  section?: string;
  width?: "full" | "half" | "third";
  help_text?: string;
  options?: { label: string; value: string }[];
  min?: number;
  max?: number;
  integer?: boolean;
}

export interface RewriteDocumentTemplate {
  id: number;
  name: string;
  description: string | null;
  purpose: RewriteDocumentPurpose;
  contract_type: RewriteDocumentContractType | null;
  selection_type?: RewriteDocumentSelectionType;
  form_id?: number | null;
  form_version?: number | null;
  form_name?: string | null;
  line_of_business_id: number | null;
  line_of_business_name: string | null;
  document_category_id: number;
  document_category_name: string | null;
  original_filename: string;
  file_type: RewriteDocumentFileType;
  /** Word alias or PDF field name → context path. */
  field_mappings: Record<string, RewriteDocumentMapping>;
  input_fields: RewriteDocumentInputField[];
  blank_fields?: string[];
  is_builtin: boolean;
  replaces_template_id: number | null;
  is_active: boolean;
  uploaded_by: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface RewriteDocumentTemplateDetail extends RewriteDocumentTemplate {
  /** Word variables used by the file, or the PDF's form field names. */
  template_fields: string[];
  pdf_fields?: RewritePdfField[];
}

export type RewritePdfField = components["schemas"]["RewritePdfFieldResponse"];

export interface RewritePdfMappingRule {
  source: string;
  format?: "raw" | "yes_no" | "day" | "month" | "year" | "date" | "currency" | "number" | "join";
  contains?: string;
  when?: string;
  when_value?: string;
  blank_if_missing?: boolean;
  option_map?: Record<string, string>;
}
export type RewriteDocumentMapping = string | RewritePdfMappingRule;

export interface RewriteDocumentTemplateQuery {
  purpose?: RewriteDocumentPurpose;
  contract_type?: RewriteDocumentContractType;
  line_of_business_id?: number;
  form_id?: number;
  form_version?: number;
  /** Admin only. */
  include_inactive?: boolean;
}

export interface RewriteDocumentTemplateSettings {
  name: string;
  description?: string | null;
  purpose: RewriteDocumentPurpose;
  selection_type?: RewriteDocumentSelectionType;
  /** Null or omitted shares the template with every contract type. */
  contract_type?: RewriteDocumentContractType | null;
  form_id?: number | null;
  form_version?: number | null;
  line_of_business_id?: number | null;
  document_category_id: number;
  /** Only a built-in template can be replaced; a branded copy keeps its purpose and scope. */
  replaces_template_id?: number | null;
  field_mappings?: Record<string, RewriteDocumentMapping>;
  input_fields?: RewriteDocumentInputField[];
  blank_fields?: string[];
}

export type RewriteDocumentTemplateUpdate = Partial<
  Omit<RewriteDocumentTemplateSettings, "replaces_template_id">
> & { is_active?: boolean };

export type RewriteDocumentFieldScope = "policy" | "change" | "cancellation";
export type RewriteDocumentFieldType =
  | "string"
  | "number"
  | "currency"
  | "date"
  | "boolean"
  | "array";

export type RewriteDocumentCatalogueField =
  components["schemas"]["RewriteDocumentCatalogueFieldResponse"];

export type RewriteDocumentFieldCatalogue =
  components["schemas"]["RewriteDocumentFieldCatalogueResponse"];

export interface RewriteDocumentFieldCatalogueQuery {
  contract_type?: RewriteDocumentContractType;
  line_of_business_id?: number;
  form_id?: number;
  form_version?: number;
  selection_type?: RewriteDocumentSelectionType;
}

export interface RewriteDocumentAssets {
  quote_version: number;
  assets: {
    vehicles: { key: string; label: string }[];
    locations: { key: string; label: string }[];
  };
}
export type RewriteLiabilitySlipsPayload = { vehicle_keys: string[] } & (
  | { saved_quote: true; version: number }
  | { revision_id: number }
);
export type RewriteAutoBinderPayload = RewriteLiabilitySlipsPayload;
export type RewriteHomeBinderPayload = { location_keys: string[] } & (
  | { saved_quote: true; version: number }
  | { revision_id: number }
);
export interface RewriteCommercialLiabilityCustomCoverage {
  description?: string | null;
  deductible?: string | number | null;
  limit?: string | number | null;
}
export type RewriteCommercialLiabilityCertPayload = {
  certificate_holder_id?: number | null;
  additional_insured_id?: number | null;
  additional_insured_same_as_holder?: boolean;
  description_line1?: string | null;
  description_line2?: string | null;
  cancellation_notice_days?: string | number | null;
  custom_coverages?: RewriteCommercialLiabilityCustomCoverage[];
  broker_fax?: string | null;
  reissued_from_id?: number | null;
  supersede_previous?: boolean;
  delivery_email?: string | null;
  notes?: string | null;
} & ({ saved_quote: true; version: number } | { revision_id: number });

export type RewriteCertificateStatus = "active" | "superseded" | "cancelled" | "inactive";
export type RewriteCertificateDeliveryMethod = "smtp" | "outlook_eml" | "external";

export interface RewriteCertificateContactSnapshot {
  name?: string | null;
  address1?: string | null;
  address2?: string | null;
  city?: string | null;
  province?: string | null;
  postal_code?: string | null;
}

export interface RewriteCertificate {
  id: number;
  client_customer_code: string;
  quote_id: number;
  document_id: number | null;
  document_filename: string | null;
  download_url: string | null;
  certificate_kind: string;
  status: RewriteCertificateStatus;
  certificate_holder_id: number | null;
  certificate_holder: RewriteCertificateContactSnapshot | null;
  additional_insured_id: number | null;
  additional_insured_same_as_holder: boolean;
  additional_insured: RewriteCertificateContactSnapshot | null;
  description_line1: string | null;
  description_line2: string | null;
  cancellation_notice_days: string | null;
  custom_coverages: RewriteCommercialLiabilityCustomCoverage[];
  broker_fax: string | null;
  reissued_from_id: number | null;
  superseded_by_id: number | null;
  delivery_email: string | null;
  delivery_method: string | null;
  sent_at: string | null;
  sent_by_email: string | null;
  issued_at: string | null;
  issued_by_email: string | null;
  notes: string | null;
  policy_number: string | null;
  policy_start_date: string | null;
  policy_expiry_date: string | null;
  insurer_name: string | null;
}

export interface RewriteQuoteCertificatesResult {
  quote_id: number;
  renewal_of_id: number | null;
  smtp_configured: boolean;
  certificates: RewriteCertificate[];
  prior_term_certificates: RewriteCertificate[];
}

export interface RewriteCertificateUpdatePayload {
  status?: "active" | "inactive";
  delivery_email?: string | null;
  notes?: string | null;
}

export interface RewriteCertificateBatchReissueItem {
  source_certificate_id: number;
  description_line1?: string | null;
  description_line2?: string | null;
  cancellation_notice_days?: string | number | null;
  delivery_email?: string | null;
  notes?: string | null;
  supersede_previous?: boolean;
}

export interface RewriteCertificateBatchReissuePayload {
  items: RewriteCertificateBatchReissueItem[];
  saved_quote?: boolean;
  revision_id?: number | null;
  version?: number | null;
}

export interface RewriteCertificateBatchReissueResult {
  created: Array<{
    certificate: RewriteCertificate;
    document: RewriteGeneratedDocument;
    download_url: string;
  }>;
  count: number;
}

export interface RewriteCertificateDeliverPayload {
  method: RewriteCertificateDeliveryMethod;
  to_email: string;
  cc_emails?: string[];
  subject?: string | null;
  body?: string | null;
  use_branded_html?: boolean;
}

export interface RewriteCertificateDeliverResult {
  certificate: RewriteCertificate;
  email_log_id: number | null;
  activity_id: number | null;
}
export interface RewriteDocumentGeneratePayload {
  template_id: number;
  inputs: RewriteDocumentInputValues;
  selection_key?: string;
  overflow_confirmation?: string;
}

/** Date `YYYY-MM-DD`, number, boolean or a contact id; null when left empty. */
export type RewriteDocumentInputValue = string | number | boolean | null;
export type RewriteDocumentInputValues = Record<string, RewriteDocumentInputValue>;

export interface RewriteGeneratedDocument {
  id: number;
  filename: string;
  mime_type: string | null;
  file_size: number | null;
  uploaded_by: string | null;
  uploaded_at: string | null;
  notes: string | null;
  policy_number: string | null;
  policy_rewrite_quote_id: number | null;
  policy_rewrite_revision_id: number | null;
  policy_rewrite_cancellation_id: number | null;
  policy_rewrite_document_template_id: number | null;
  document_category_id: number | null;
  category_name: string | null;
}

export interface RewriteGenerateDocumentResult {
  document: RewriteGeneratedDocument;
  download_url: string;
  certificate?: RewriteCertificate;
}

export interface RewritePolicyUntrackedFile {
  filename: string;
  file_path: string;
  file_size: number;
  mime_type: string;
}

export interface RewritePolicyScanResult {
  directory: string;
  count: number;
  files: RewritePolicyUntrackedFile[];
}

export interface RewritePolicyImportFileItem {
  file_path: string;
  filename: string;
  document_category_id: number;
  mime_type?: string;
  notes?: string;
}

export interface RewritePolicyImportResult {
  imported: number;
  imported_count: number;
  documents: RewriteGeneratedDocument[];
  errors: string[];
}

export interface RewriteCommercialVehicleSupplementPayload {
  saved_quote?: boolean;
  revision_id?: number | null;
  version?: number | null;
}

export interface RewritePolicyChangeLetterPayload {
  note?: string | null;
  driver_removal_reason?: string | null;
  opcf_28a_required?: boolean | null;
}

export interface RewritePolicyMergePayload {
  document_ids: number[];
  output_filename: string;
  category_id?: number | null;
  notes?: string;
}

export interface RewriteTemplateTestSource {
  quote_id: number;
  customer_code: string;
  account_name: string;
  policy_number: string | null;
  status: string;
  line_of_business_name: string;
  contract_type: string;
  start_date: string;
  expiry_date: string;
  latest_change_revision_id: number | null;
  active_cancellation_id: number | null;
}

export interface RewriteTemplateTestSourcesQuery {
  q?: string;
  contract_type?: RewriteDocumentContractType | null;
  line_of_business_id?: number | null;
  form_id?: number | null;
  form_version?: number | null;
  use_draft_scope?: boolean;
  limit?: number;
}

export interface RewriteTemplateTestPreviewPayload {
  customer_code: string;
  quote_id: number;
  revision_id?: number | null;
  cancellation_id?: number | null;
  saved_quote?: boolean;
  selection_key?: string | null;
  inputs?: RewriteDocumentInputValues;
  purpose?: RewriteDocumentPurpose;
  selection_type?: RewriteDocumentSelectionType;
  contract_type?: RewriteDocumentContractType | null;
  form_id?: number | null;
  form_version?: number | null;
  line_of_business_id?: number | null;
  field_mappings?: Record<string, RewriteDocumentMapping>;
  input_fields?: RewriteDocumentInputField[];
  blank_fields?: string[];
}

type ApiEnvelope<T> = { success: boolean; data: T };

// ─── Helpers ─────────────────────────────────────────────────────────────────

export function rewriteDocumentPurposeLabel(purpose: RewriteDocumentPurpose): string {
  return REWRITE_DOCUMENT_PURPOSES.find((item) => item.value === purpose)?.label ?? purpose;
}

const FILE_TYPE_LABELS: Record<RewriteDocumentFileType, string> = {
  docx: "Word document",
  pdf_form: "Fillable PDF",
};

export function rewriteDocumentFileTypeLabel(fileType: RewriteDocumentFileType): string {
  return FILE_TYPE_LABELS[fileType] ?? fileType;
}

/**
 * Catalogue scopes a template may map from. `change.*` only exists for change
 * letters and `cancellation.*` only for cancellation letters.
 */
export function catalogueScopesForPurpose(
  purpose: RewriteDocumentPurpose,
): RewriteDocumentFieldScope[] {
  if (purpose === "change_letter") return ["policy", "change"];
  if (purpose === "cancellation_letter") return ["policy", "cancellation"];
  return ["policy"];
}

/** Generated files carry a unique suffix; users should see and save the plain name. */
export function rewriteDocumentDisplayName(filename: string): string {
  return filename.replace(/_[0-9a-f]{12}(\.[A-Za-z0-9]+)$/, "$1");
}

// ─── API ─────────────────────────────────────────────────────────────────────

const quoteBase = (customerCode: string, quoteId: number) =>
  `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}`;

export const policyRewriteDocumentsApi = {
  async listTemplates(
    params: RewriteDocumentTemplateQuery = {},
  ): Promise<RewriteDocumentTemplate[]> {
    const response = await api.get<ApiEnvelope<RewriteDocumentTemplate[]>>(
      "/policy-rewrite/document-templates",
      { params },
    );
    return response.data.data;
  },

  async getTemplate(templateId: number): Promise<RewriteDocumentTemplateDetail> {
    const response = await api.get<ApiEnvelope<RewriteDocumentTemplateDetail>>(
      `/policy-rewrite/document-templates/${templateId}`,
    );
    return response.data.data;
  },

  async createTemplate(
    file: File,
    settings: RewriteDocumentTemplateSettings,
  ): Promise<RewriteDocumentTemplate> {
    const form = new FormData();
    form.append("file", file);
    form.append("metadata", JSON.stringify(settings));
    const response = await api.post<ApiEnvelope<RewriteDocumentTemplate>>(
      "/policy-rewrite/document-templates",
      form,
    );
    return response.data.data;
  },

  async updateTemplate(
    templateId: number,
    payload: RewriteDocumentTemplateUpdate,
  ): Promise<RewriteDocumentTemplate> {
    const response = await api.put<ApiEnvelope<RewriteDocumentTemplate>>(
      `/policy-rewrite/document-templates/${templateId}`,
      payload,
    );
    return response.data.data;
  },

  /** The uploaded template source (admin only). */
  async downloadTemplateFile(templateId: number): Promise<Blob> {
    const response = await api.get<Blob>(`/policy-rewrite/document-templates/${templateId}/file`, {
      responseType: "blob",
    });
    return response.data;
  },

  async listTemplateTestSources(
    templateId: number,
    params: RewriteTemplateTestSourcesQuery = {},
  ): Promise<RewriteTemplateTestSource[]> {
    const cleaned = Object.fromEntries(
      Object.entries(params).filter(([, value]) => value !== undefined && value !== null && value !== ""),
    );
    const response = await api.get<ApiEnvelope<RewriteTemplateTestSource[]>>(
      `/policy-rewrite/document-templates/${templateId}/test-sources`,
      { params: cleaned },
    );
    return response.data.data;
  },

  async renderTemplateTestPreview(
    templateId: number,
    payload: RewriteTemplateTestPreviewPayload,
  ): Promise<Blob> {
    const response = await api.post<Blob>(
      `/policy-rewrite/document-templates/${templateId}/test-preview`,
      payload,
      { responseType: "blob" },
    );
    return response.data;
  },

  async getFieldCatalogue(
    params: RewriteDocumentFieldCatalogueQuery,
  ): Promise<RewriteDocumentFieldCatalogue> {
    const response = await api.get<ApiEnvelope<RewriteDocumentFieldCatalogue>>(
      "/policy-rewrite/document-field-catalogue",
      { params },
    );
    return response.data.data;
  },

  async getSourceAssets(
    customerCode: string,
    quoteId: number,
    params: { revision_id?: number; cancellation_id?: number; saved_quote?: boolean },
  ): Promise<RewriteDocumentAssets> {
    return (
      await api.get<ApiEnvelope<RewriteDocumentAssets>>(
        `${quoteBase(customerCode, quoteId)}/document-fields`,
        { params },
      )
    ).data.data;
  },

  async generateFromQuote(
    customerCode: string,
    quoteId: number,
    payload: RewriteDocumentGeneratePayload,
  ) {
    return (
      await api.post<ApiEnvelope<RewriteGenerateDocumentResult>>(
        `${quoteBase(customerCode, quoteId)}/documents`,
        payload,
      )
    ).data.data;
  },

  async generateLiabilitySlips(
    customerCode: string,
    quoteId: number,
    payload: RewriteLiabilitySlipsPayload,
  ): Promise<RewriteGenerateDocumentResult> {
    return (
      await api.post<ApiEnvelope<RewriteGenerateDocumentResult>>(
        `${quoteBase(customerCode, quoteId)}/liability-slips`,
        payload,
      )
    ).data.data;
  },

  async generateAutoBinder(
    customerCode: string,
    quoteId: number,
    payload: RewriteAutoBinderPayload,
  ): Promise<RewriteGenerateDocumentResult> {
    return (
      await api.post<ApiEnvelope<RewriteGenerateDocumentResult>>(
        `${quoteBase(customerCode, quoteId)}/auto-binder`,
        payload,
      )
    ).data.data;
  },

  async generateHomeBinder(
    customerCode: string,
    quoteId: number,
    payload: RewriteHomeBinderPayload,
  ): Promise<RewriteGenerateDocumentResult> {
    return (
      await api.post<ApiEnvelope<RewriteGenerateDocumentResult>>(
        `${quoteBase(customerCode, quoteId)}/home-binder`,
        payload,
      )
    ).data.data;
  },

  async generateCommercialLiabilityCertificate(
    customerCode: string,
    quoteId: number,
    payload: RewriteCommercialLiabilityCertPayload,
  ): Promise<RewriteGenerateDocumentResult> {
    return (
      await api.post<ApiEnvelope<RewriteGenerateDocumentResult>>(
        `${quoteBase(customerCode, quoteId)}/commercial-liability-certificate`,
        payload,
      )
    ).data.data;
  },

  async listQuoteCertificates(
    customerCode: string,
    quoteId: number,
  ): Promise<RewriteQuoteCertificatesResult> {
    return (
      await api.get<ApiEnvelope<RewriteQuoteCertificatesResult>>(
        `${quoteBase(customerCode, quoteId)}/certificates`,
      )
    ).data.data;
  },

  async listAccountCertificates(customerCode: string): Promise<RewriteCertificate[]> {
    return (
      await api.get<ApiEnvelope<RewriteCertificate[]>>(
        `/accounts/${encodeURIComponent(customerCode)}/policy-rewrite/certificates`,
      )
    ).data.data;
  },

  async batchReissueCertificates(
    customerCode: string,
    quoteId: number,
    payload: RewriteCertificateBatchReissuePayload,
  ): Promise<RewriteCertificateBatchReissueResult> {
    return (
      await api.post<ApiEnvelope<RewriteCertificateBatchReissueResult>>(
        `${quoteBase(customerCode, quoteId)}/certificates/batch-reissue`,
        payload,
      )
    ).data.data;
  },

  async updateCertificate(
    customerCode: string,
    quoteId: number,
    certificateId: number,
    payload: RewriteCertificateUpdatePayload,
  ): Promise<RewriteCertificate> {
    return (
      await api.patch<ApiEnvelope<RewriteCertificate>>(
        `${quoteBase(customerCode, quoteId)}/certificates/${certificateId}`,
        payload,
      )
    ).data.data;
  },

  async deliverCertificate(
    customerCode: string,
    quoteId: number,
    certificateId: number,
    payload: RewriteCertificateDeliverPayload,
  ): Promise<RewriteCertificateDeliverResult> {
    return (
      await api.post<ApiEnvelope<RewriteCertificateDeliverResult>>(
        `${quoteBase(customerCode, quoteId)}/certificates/${certificateId}/deliver`,
        payload,
      )
    ).data.data;
  },

  async exportCertificateEml(
    customerCode: string,
    quoteId: number,
    certificateId: number,
    payload: Omit<RewriteCertificateDeliverPayload, "method">,
  ): Promise<{ blob: Blob; filename: string }> {
    const response = await api.post<Blob>(
      `${quoteBase(customerCode, quoteId)}/certificates/${certificateId}/deliver`,
      { ...payload, method: "outlook_eml" },
      { responseType: "blob" },
    );
    const disposition = String(response.headers["content-disposition"] ?? "");
    const match = /filename="?([^";]+)"?/i.exec(disposition);
    const filename = match?.[1] ?? `Certificate_${certificateId}.eml`;
    return { blob: response.data, filename };
  },

  async generateCommercialVehicleSupplement(
    customerCode: string,
    quoteId: number,
    payload: RewriteCommercialVehicleSupplementPayload,
  ): Promise<RewriteGenerateDocumentResult> {
    return (
      await api.post<ApiEnvelope<RewriteGenerateDocumentResult>>(
        `${quoteBase(customerCode, quoteId)}/commercial-vehicle-supplement`,
        payload,
      )
    ).data.data;
  },

  async generatePolicyChangeLetter(
    customerCode: string,
    quoteId: number,
    changeId: number,
    payload: RewritePolicyChangeLetterPayload = {},
  ): Promise<RewriteGenerateDocumentResult> {
    return (
      await api.post<ApiEnvelope<RewriteGenerateDocumentResult>>(
        `${quoteBase(customerCode, quoteId)}/changes/${changeId}/change-letter`,
        payload,
      )
    ).data.data;
  },

  async listPolicyDocuments(
    customerCode: string,
    quoteId: number,
  ): Promise<RewriteGeneratedDocument[]> {
    const response = await api.get<ApiEnvelope<RewriteGeneratedDocument[]>>(
      `${quoteBase(customerCode, quoteId)}/documents`,
    );
    return response.data.data;
  },

  async scanPolicyDocuments(
    customerCode: string,
    quoteId: number,
  ): Promise<RewritePolicyScanResult> {
    const response = await api.get<ApiEnvelope<RewritePolicyScanResult>>(
      `${quoteBase(customerCode, quoteId)}/documents/scan`,
    );
    return response.data.data;
  },

  async importPolicyDocuments(
    customerCode: string,
    quoteId: number,
    files: RewritePolicyImportFileItem[],
  ): Promise<RewritePolicyImportResult> {
    const response = await api.post<ApiEnvelope<RewritePolicyImportResult>>(
      `${quoteBase(customerCode, quoteId)}/documents/import`,
      { files },
    );
    return response.data.data;
  },

  async mergePolicyDocuments(
    customerCode: string,
    quoteId: number,
    payload: RewritePolicyMergePayload,
  ): Promise<RewriteGenerateDocumentResult> {
    const response = await api.post<ApiEnvelope<RewriteGenerateDocumentResult>>(
      `${quoteBase(customerCode, quoteId)}/documents/merge`,
      payload,
    );
    return response.data.data;
  },

  /** Typed `inputs` are sent once and never stored by the server or the client. */
  async generateFromRevision(
    customerCode: string,
    quoteId: number,
    revisionId: number,
    payload: RewriteDocumentGeneratePayload,
  ): Promise<RewriteGenerateDocumentResult> {
    const response = await api.post<ApiEnvelope<RewriteGenerateDocumentResult>>(
      `${quoteBase(customerCode, quoteId)}/revisions/${revisionId}/documents`,
      payload,
    );
    return response.data.data;
  },

  async generateFromCancellation(
    customerCode: string,
    quoteId: number,
    cancellationId: number,
    payload: RewriteDocumentGeneratePayload,
  ): Promise<RewriteGenerateDocumentResult> {
    const response = await api.post<ApiEnvelope<RewriteGenerateDocumentResult>>(
      `${quoteBase(customerCode, quoteId)}/cancellations/${cancellationId}/documents`,
      payload,
    );
    return response.data.data;
  },

  viewDocument(documentId: number): Promise<Blob> {
    return documentsApi.view(documentId);
  },

  downloadDocument(documentId: number): Promise<Blob> {
    return documentsApi.download(documentId);
  },

  deleteDocument(documentId: number): Promise<void> {
    return documentsApi.delete(documentId);
  },
};
