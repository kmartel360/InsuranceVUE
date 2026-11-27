import type { components } from "@/api/generated/schema";
import { api } from "@/services/api";

type ApiSchemas = components["schemas"];

export type DocumentTemplateListResponse = ApiSchemas["DocumentTemplateListResponse"];
export type DocumentTemplateSummaryResponse = ApiSchemas["DocumentTemplateSummaryResponse"];
export type DocumentTemplateDetailResponse = ApiSchemas["DocumentTemplateDetailResponse"];
export type DocumentTemplateUpdateRequest = ApiSchemas["DocumentTemplateUpdateRequest"];
export type DocumentTemplateUpdateResponse = ApiSchemas["DocumentTemplateUpdateResponse"];
export type DocumentTemplateUploadResponse = ApiSchemas["DocumentTemplateUploadResponse"];
export type DocumentTemplateDeleteResponse = ApiSchemas["DocumentTemplateDeleteResponse"];
export type DocumentTemplateFieldMappingsRequest =
  ApiSchemas["DocumentTemplateFieldMappingsRequest"];
export type GenerateTemplateDocumentRequest = ApiSchemas["GenerateTemplateDocumentRequest"];
export type GenerateTemplateDocumentEnvelope = ApiSchemas["GenerateTemplateDocumentEnvelope"];
export type GeneratedTemplateDocumentResponse = ApiSchemas["GeneratedTemplateDocumentResponse"];
export type TemplateAvailableTablesResponse = ApiSchemas["TemplateAvailableTablesResponse"];
export type TemplateTableFieldsResponse = ApiSchemas["TemplateTableFieldsResponse"];

// ─── Types ────────────────────────────────────────────────────────────────────

export interface CustomFieldDef {
  name: string;
  /** Human-readable label shown to users. Falls back to auto-formatted name if omitted. */
  label?: string;
  field_type: "text" | "checkbox" | "date" | "radio";
  default_value: string | boolean | null;
  /** Option strings for radio fields (e.g. ['Yes', 'No', 'N/A']) */
  options?: string[];
}

export interface DatabaseFieldMapping {
  variable_name: string;
  source_table: string;
  source_field: string;
}

export interface FieldMappingsPayload {
  database_fields?: DatabaseFieldMapping[];
  custom_fields?: CustomFieldDef[];
}

export interface TableInfo {
  name: string;
  label: string;
  category?: string;
}

export interface FieldInfo {
  name: string;
  label: string;
  type?: string;
  /** Group label for fields with many sub-sections (e.g. commercial_coverage's "Property", "Liability", etc.) */
  category?: string;
}

export interface TemplateUploadMetadata {
  name: string;
  description?: string;
  category?: string;
  requires_policy?: boolean;
  policy_type?: string | null;
  show_coverages?: boolean;
  show_certificate_holder?: boolean;
  show_named_insured?: boolean;
  /** Explicit hook for code that looks up "the" template for a system purpose (e.g. 'policy_change_letter') */
  template_purpose?: string | null;
  /** Scopes the field-mapping picker to this CoverageTemplate's assigned components */
  coverage_template_id?: number | null;
}

export interface TemplateUpdatePayload {
  name?: string;
  description?: string;
  category?: string;
  requires_policy?: boolean;
  policy_type?: string | null;
  show_coverages?: boolean;
  show_certificate_holder?: boolean;
  show_named_insured?: boolean;
  is_active?: boolean;
  template_purpose?: string | null;
  coverage_template_id?: number | null;
}

export interface DocumentTemplate {
  id: number;
  name: string;
  description: string | null;
  category: string | null;
  template_filename: string;
  template_path?: string | null;
  file_size: number | null;
  uploaded_at: string | null;
  is_active: boolean;
  requires_policy: boolean;
  policy_type: string | null;
  show_coverages: boolean;
  show_certificate_holder: boolean;
  show_named_insured: boolean;
  version: number;
  /** 'docx' = Word/Jinja2 template; 'pdf_form' = AcroForm PDF filled via pdftk */
  template_type: "docx" | "pdf_form";
  /** Explicit hook for code that looks up "the" template for a system purpose (e.g. 'policy_change_letter') */
  template_purpose?: string | null;
  /** CoverageTemplate this document is scoped to, if any — narrows the field-mapping picker */
  coverage_template_id?: number | null;
  field_count?: number;
  generation_count?: number;
  last_generated_at?: string | null;
  /** Parsed when fetching a single template — may be null on list responses */
  field_mappings?: {
    database_fields: Array<{ variable_name: string; source_table: string; source_field: string }>;
    custom_fields: CustomFieldDef[];
    extracted_variables: string[];
  } | null;
}

export interface GeneratePayload {
  client_code: string;
  policy_id?: number | null;
  custom_values?: Record<string, string | boolean>;
  certificate_holder?: { id: number } | null;
  named_insured?: { id: number } | null;
  activity_params?: {
    description?: string;
    status?: string;
    priority?: string;
  };
  /** Ordered 0-based vehicle indices for auto_vehicle_selected_N mappings */
  selected_vehicle_indices?: number[];
}

export function isAccountDocumentTable(name: string): boolean {
  return ["client", "account_member", "contact", "named_insured_contact"].includes(name);
}

export function isAccountDocumentTemplate(template: DocumentTemplate): boolean {
  return (
    !template.requires_policy &&
    !template.policy_type &&
    !template.show_coverages &&
    !template.template_purpose &&
    !template.coverage_template_id &&
    (template.field_mappings?.database_fields ?? []).every(
      (field) => !field.source_table || isAccountDocumentTable(field.source_table),
    )
  );
}

export interface GeneratedDocument {
  id: number;
  filename: string;
  file_size: number | null;
  upload_at: string | null;
  download_url: string;
}

// ─── API ─────────────────────────────────────────────────────────────────────

export const templateApi = {
  /**
   * List all active templates (or all if is_active not specified).
   */
  async list(
    params: { is_active?: boolean; category?: string; search?: string } = {},
  ): Promise<DocumentTemplate[]> {
    const res = await api.get<
      DocumentTemplateListResponse & { templates?: DocumentTemplate[] }
    >("/document-templates", { params });
    return (res.data.templates ?? res.data.data ?? []) as unknown as DocumentTemplate[];
  },

  /**
   * Fetch a single template with full field mappings and custom fields.
   */
  async get(id: number): Promise<DocumentTemplate> {
    const res = await api.get<DocumentTemplateDetailResponse>(`/document-templates/${id}`);
    return res.data as unknown as DocumentTemplate;
  },

  /**
   * Generate a document from a template.
   */
  async generate(templateId: number, payload: GeneratePayload): Promise<GeneratedDocument> {
    const res = await api.post<GenerateTemplateDocumentEnvelope>(
      `/document-templates/${templateId}/generate`,
      payload,
    );
    return res.data.document as unknown as GeneratedDocument;
  },

  /**
   * Download a generated document and return a Blob for browser download.
   */
  async downloadBlob(documentId: number): Promise<{ blob: Blob; filename: string }> {
    const res = await api.get(`/documents/${documentId}/download`, { responseType: "blob" });
    // Try to extract filename from Content-Disposition header
    const disposition: string = res.headers["content-disposition"] ?? "";
    const match = disposition.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
    const filename = match ? match[1].replace(/['"]/g, "") : `document_${documentId}.pdf`;
    return { blob: res.data as Blob, filename };
  },

  /**
   * Upload a new .docx template (multipart/form-data).
   */
  async upload(file: File, metadata: TemplateUploadMetadata): Promise<DocumentTemplate> {
    const form = new FormData();
    form.append("file", file);
    form.append("name", metadata.name);
    if (metadata.description) form.append("description", metadata.description);
    if (metadata.category) form.append("category", metadata.category);
    form.append("requires_policy", String(metadata.requires_policy ?? false));
    form.append("show_coverages", String(metadata.show_coverages ?? false));
    form.append("show_certificate_holder", String(metadata.show_certificate_holder ?? false));
    form.append("show_named_insured", String(metadata.show_named_insured ?? false));
    if (metadata.policy_type) form.append("policy_type", metadata.policy_type);
    if (metadata.template_purpose) form.append("template_purpose", metadata.template_purpose);
    if (metadata.coverage_template_id)
      form.append("coverage_template_id", String(metadata.coverage_template_id));
    const res = await api.post<DocumentTemplateUploadResponse>("/document-templates/upload", form, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return (res.data.template ?? res.data) as unknown as DocumentTemplate;
  },

  /**
   * Update template metadata.
   */
  async update(id: number, payload: TemplateUpdatePayload): Promise<DocumentTemplate> {
    const res = await api.put<DocumentTemplateUpdateResponse>(`/document-templates/${id}`, payload);
    return (res.data.template ?? res.data) as unknown as DocumentTemplate;
  },

  /**
   * Delete a template.
   */
  async delete(id: number): Promise<DocumentTemplateDeleteResponse> {
    const res = await api.delete<DocumentTemplateDeleteResponse>(`/document-templates/${id}`);
    return res.data;
  },

  /**
   * Save field mappings (database + custom) for a template.
   */
  async saveFieldMappings(id: number, mappings: FieldMappingsPayload): Promise<DocumentTemplate> {
    const res = await api.post<DocumentTemplateDetailResponse>(
      `/document-templates/${id}/field-mappings`,
      mappings,
    );
    return res.data as unknown as DocumentTemplate;
  },

  /**
   * Get all available source tables for field mapping. Pass the DocumentTemplate's
   * id to scope the commercial sources to its assigned CoverageTemplate, if any.
   */
  async getAvailableTables(documentTemplateId?: number): Promise<TableInfo[]> {
    const res = await api.get<TemplateAvailableTablesResponse>(
      "/template-fields/available-tables",
      {
        params: documentTemplateId ? { document_template_id: documentTemplateId } : {},
      },
    );
    return res.data.tables as unknown as TableInfo[];
  },

  /**
   * Get fields for a specific source table. Pass the DocumentTemplate's id to scope
   * 'commercial_policy_coverage' fields to its assigned CoverageTemplate, if any.
   */
  async getTableFields(tableName: string, documentTemplateId?: number): Promise<FieldInfo[]> {
    const res = await api.get<TemplateTableFieldsResponse>(
      `/template-fields/table/${tableName}/fields`,
      {
        params: documentTemplateId ? { document_template_id: documentTemplateId } : {},
      },
    );
    return res.data.fields as unknown as FieldInfo[];
  },

  /**
   * Load document categories filtered to client_document type.
   */
  async listCategories(): Promise<Array<{ id: number; name: string; is_active: boolean }>> {
    const res = await api.get("/document-categories", {
      params: { category_type: "client_document" },
    });
    // Backend can return array or { data: [...] }
    const raw = res.data;
    return (Array.isArray(raw) ? raw : ((raw as any).data ?? [])) as Array<{
      id: number;
      name: string;
      is_active: boolean;
    }>;
  },
};
