import { api } from "@/services/api";

// ─── Raw API shapes ────────────────────────────────────────────────────────────

/** A document template record (commapp_document_templates). */
export interface DocumentTemplate {
  id: number;
  name: string;
  description?: string;
  file_path: string;
  detected_placeholders?: string[];
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

/** Paginated response for GET /templates */
interface TemplatesListResponse {
  templates: DocumentTemplate[];
  total: number;
  pagination?: { total?: number; page?: number; per_page?: number };
}

/** A single field definition inside a FormComponent's field_schema. */
export interface FormField {
  key: string;
  label: string;
  type:
    | "text"
    | "number"
    | "email"
    | "date"
    | "tel"
    | "currency"
    | "password"
    | "checkbox"
    | "checkbox_group"
    | "radio"
    | "textarea"
    | "select"
    | "label"
    | "break"
    | "divider";
  required?: boolean;
  md?: number; // column span 1–12 (primary — matches backend storage)
  width?: number; // alias for md
  name?: string; // backend alias for key
  placeholder?: string;
  options?: Array<{ label: string; value: string }>;
  conditional?: { field: string; operator?: string; value: string }; // primary — matches backend storage
  visible_if?: { field: string; value: any }; // alias for conditional
  prefix?: string;
  suffix?: string;
}

/** A reusable form component from the section library (commapp_form_components). */
export interface FormComponent {
  id: number;
  code: string;
  name: string;
  description?: string;
  section_type:
    | "form"
    | "table"
    | "repeater"
    | "conditional"
    | "hardcoded_coverage"
    | "form_group"
    | "textarea"
    | "checkbox_group";
  vue_component_name?: string;
  field_schema: {
    type?: string;
    version?: string;
    fields?: FormField[];
    min_rows?: number;
    max_rows?: number;
    add_button_text?: string;
    columns?: FormField[];
  };
  default_props?: Record<string, unknown>;
  placeholder_map?: Record<string, string>;
  icon?: string;
  is_active: boolean;
}

/** Paginated list response from GET /section-library */
interface SectionLibraryListResponse {
  components: FormComponent[];
  total: number;
  page: number;
  limit: number;
}

// Aliases used by admin builder pages
export type LibraryComponent = FormComponent;
export type FieldDef = FormField;

export interface RawStep {
  id: number;
  name: string;
  code?: string;
  description?: string;
  category?: string;
  order_priority: number;
  is_active?: boolean;
}

export interface RawComponent {
  id: number;
  name: string;
  section_type?: string;
  code?: string;
  is_active?: boolean;
}

export interface WizardConfigStep {
  step_id: number;
  name: string;
  description?: string;
  components: number[];
}

export interface WizardConfig {
  steps?: WizardConfigStep[];
}

export interface ApplicationType {
  id: number;
  name: string;
  code: string;
  description?: string;
  is_active: boolean;
  enabled_components?: number[];
  available_coverages?: string[] | null;
  wizard_config?: WizardConfig | null;
}

// ─── UI-extended types (include/exclude flags added by the page) ───────────────

export interface WizardComponent extends RawComponent {
  included: boolean;
}

export interface WizardStep extends RawStep {
  included: boolean;
  children: WizardComponent[];
}

// ─── Response envelopes ────────────────────────────────────────────────────────

interface GetApplicationTypesResponse {
  application_types: ApplicationType[];
}

interface GetSectionsResponse {
  steps: RawStep[];
}

interface GetSectionComponentsResponse {
  components: RawComponent[];
}

// ─── Request payloads ──────────────────────────────────────────────────────────

export interface UpdateApplicationTypePayload {
  enabled_components?: number[];
  wizard_config?: WizardConfig;
  available_coverages?: string[];
}

// ─── API ──────────────────────────────────────────────────────────────────────

export const commercialWizardApi = {
  getApplicationTypes(params: { is_active?: boolean } = {}) {
    return api.get<GetApplicationTypesResponse>("/template-management/application-types", {
      params,
    });
  },

  getApplicationType(id: number) {
    return api.get<ApplicationType>(`/template-management/application-types/${id}`);
  },

  getSections(params: { is_active?: boolean } = {}) {
    return api.get<GetSectionsResponse>("/template-management/components", { params });
  },

  getSectionComponents(stepId: number) {
    return api.get<GetSectionComponentsResponse>(
      `/template-management/components/${stepId}/components`,
    );
  },

  createApplicationType(formData: FormData) {
    return api.post<ApplicationType>("/template-management/application-types", formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });
  },

  updateApplicationType(id: number, data: UpdateApplicationTypePayload) {
    return api.put<ApplicationType>(`/template-management/application-types/${id}`, data);
  },

  deleteApplicationType(id: number) {
    return api.delete(`/template-management/application-types/${id}`);
  },

  generatePlaceholderReference(id: number) {
    return api.get<ArrayBuffer>(
      `/template-management/application-types/${id}/placeholder-reference`,
      { responseType: "arraybuffer" },
    );
  },

  updateSection(id: number, data: Partial<RawStep>) {
    return api.put(`/template-management/components/${id}`, data);
  },

  createSection(data: Partial<RawStep>) {
    return api.post<RawStep>("/template-management/components", data);
  },

  deleteSection(id: number) {
    return api.delete(`/template-management/components/${id}`);
  },

  // ─── Templates (commapp_document_templates) ───────────────────────────────

  /** List all document templates. */
  getTemplates(
    params: { per_page?: number; page?: number; search?: string; is_active?: boolean } = {},
  ) {
    return api.get<TemplatesListResponse>("/template-management/templates", { params });
  },

  /** Get single document template by ID. */
  getTemplate(id: number) {
    return api.get<DocumentTemplate>(`/template-management/templates/${id}`);
  },

  // ─── Section Library (FormComponent CRUD) ─────────────────────────────────

  /** List all form components from the library. */
  getSectionLibraryList(
    params: { section_type?: string; is_active?: boolean; page?: number; limit?: number } = {},
  ) {
    return api.get<SectionLibraryListResponse>("/template-management/section-library", { params });
  },

  /** Get a single form component (includes full field_schema). */
  getSectionLibraryItem(id: number) {
    return api.get<FormComponent>(`/template-management/section-library/${id}`);
  },

  /** Create a new form component in the library. */
  createSectionLibraryItem(data: Partial<FormComponent>) {
    return api.post<FormComponent>("/template-management/section-library", data);
  },

  /** Update a form component (partial update). */
  updateSectionLibraryItem(id: number, data: Partial<FormComponent>) {
    return api.put<FormComponent>(`/template-management/section-library/${id}`, data);
  },

  /** Soft-delete a form component. */
  deleteSectionLibraryItem(id: number) {
    return api.delete(`/template-management/section-library/${id}`);
  },

  /** Alias for getSectionLibraryList — used by admin dashboard stats. */
  getComponents(
    params: { section_type?: string; is_active?: boolean; page?: number; per_page?: number } = {},
  ) {
    return api.get<SectionLibraryListResponse>("/template-management/section-library", { params });
  },

  // ─── Step ↔ FormComponent linking ────────────────────────────────────────

  /** Link a FormComponent (section) to a WizardStep. */
  linkComponent(
    stepId: number,
    sectionId: number,
    config: { order_position?: number; is_required?: boolean } = {},
  ) {
    return api.post(`/template-management/components/${stepId}/sections/${sectionId}`, config);
  },

  /** Unlink a FormComponent (section) from a WizardStep. */
  unlinkComponent(stepId: number, sectionId: number) {
    return api.delete(`/template-management/components/${stepId}/sections/${sectionId}`);
  },

  /** Alias for updateSectionLibraryItem — used by VisualBuilder. */
  updateComponent(id: number, data: Partial<FormComponent>) {
    return api.put<FormComponent>(`/template-management/section-library/${id}`, data);
  },

  /** Alias for createSectionLibraryItem — used by VisualBuilder. */
  createComponent(data: Partial<FormComponent>) {
    return api.post<FormComponent>("/template-management/section-library", data);
  },
};
