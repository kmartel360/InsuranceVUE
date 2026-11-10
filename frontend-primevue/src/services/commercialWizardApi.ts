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
    | "switch"
    | "label"
    | "heading"
    | "break"
    | "divider"
    | "vdivider"
    | "calculated";
  required?: boolean;
  /** Column span at the sm breakpoint (≥640 px). Mobile is always col-span-12. */
  sm?: number;
  /** Column span at the md breakpoint (≥768 px) — primary width used by the builder. */
  md?: number;
  /** Column span at the lg breakpoint (≥1024 px). */
  lg?: number;
  /** col-start offset (1–12). Shifts field right by N columns. */
  offset?: number;
  width?: number; // alias for md
  name?: string; // backend alias for key
  placeholder?: string;
  helper?: string; // caption below the field
  default?: any; // pre-filled value; use "{{current_date}}" for today's date
  readonly?: boolean; // disables input
  checkboxLabelPosition?: "left" | "right";
  mask?: "phone" | "date" | "postal"; // input mask for tel/text fields
  options?: Array<{ label: string; value: string }>;
  /** Conditional visibility rule for this field. */
  conditional?: { field: string; operator?: string; value: string };
  visible_if?: { field: string; value: any }; // alias for conditional
  /** Field is only required when this condition is met. */
  required_if?: { field: string; operator?: string; value: string };
  /** Dynamic options — options change based on another field's value. */
  dependent_options?: {
    control_field: string;
    map: Record<string, Array<{ label: string; value: string }>>;
  };
  prefix?: string;
  suffix?: string;
  /** Arithmetic formula for calculated fields. Use {field_key} tokens, e.g. "{premium} + {fee}". */
  formula?: string;
  /** Named panel key (see FormComponent.field_schema.groups) — consecutive fields sharing a `group` are wrapped in one colored-background panel. */
  group?: string;
  /** Line color for `divider`/`vdivider` (CSS color string). Omit to use the default neutral look. */
  color?: string;
  /** Line thickness in px for `divider`/`vdivider`. Defaults to 1. */
  thickness?: number;
  /** Line style for `divider`/`vdivider`. Defaults to "solid". */
  lineStyle?: "solid" | "dashed" | "dotted";
}

/** A named colored-background panel style, referenced by FormField.group. */
export interface FieldGroupStyle {
  key: string;
  label?: string;
  background?: string;
  borderColor?: string;
  placement?: "auto" | "left" | "right" | "full";
  order?: number;
}

/** A reusable form component from the section library (commapp_form_components). */
export interface FormComponent {
  id: number;
  code: string;
  name: string;
  display_label?: string;
  category?: string;
  description?: string;
  section_type:
    | "form"
    | "table"
    | "repeater"
    | "conditional"
    | "hardcoded_coverage"
    | "form_group"
    | "textarea"
    | "checkbox_group"
    | "vueform"
    | "property_locations";
  vue_component_name?: string;
  field_schema: {
    layout?: "standard" | "compact";
    compactColumns?: "auto" | "one" | "two";
    type?: string;
    version?: string;
    fields?: FormField[];
    min_rows?: number;
    max_rows?: number;
    add_button_text?: string;
    columns?: FormField[];
    /** Named colored-background panel styles, referenced by FormField.group. */
    groups?: FieldGroupStyle[];
  };
  default_props?: Record<string, unknown>;
  icon?: string;
  is_active: boolean;
}

/** Paginated list response from GET /section-library */
interface SectionLibraryListResponse {
  components: FormComponent[];
  categories: string[];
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
  // Specialty steps are optional tabs an end user attaches per-policy on the
  // Coverage page (see commercial_coverage_v2/specialty.py) instead of being
  // part of every CoverageTemplate's standard section_config.
  is_specialty?: boolean;
}

/** A section-level conditional: show the entire component only when this is satisfied. */
export interface ConditionalLogic {
  field: string;
  operator?: "equals" | "not_equals" | "truthy" | "falsy";
  value?: string;
}

export interface RawComponent {
  id: number;
  name: string;
  section_type?: string;
  code?: string;
  is_active?: boolean;
  conditional_logic?: ConditionalLogic | null;
}

export interface SectionConfigStep {
  step_id: number;
  name: string;
  description?: string;
  components: number[];
}

export interface SectionConfig {
  steps?: SectionConfigStep[];
}

export interface CoverageTemplate {
  id: number;
  name: string;
  code: string;
  description?: string;
  category?: string;
  is_active: boolean;
  is_default: boolean;
  enabled_components?: number[];
  available_coverages?: string[] | null;
  section_config?: SectionConfig | null;
}

// ─── UI-extended types (include/exclude flags added by the page) ───────────────

export interface SectionComponentUI extends RawComponent {
  included: boolean;
}

/** A TemplateSection augmented with builder-UI state (include/exclude + child components). */
export interface TemplateSectionUI extends RawStep {
  included: boolean;
  children: SectionComponentUI[];
}

// ─── Response envelopes ────────────────────────────────────────────────────────

interface GetCoverageTemplatesResponse {
  application_types: CoverageTemplate[];
}

interface GetSectionsResponse {
  steps: RawStep[];
}

interface GetSectionComponentsResponse {
  components: RawComponent[];
}

/** One step's pre-fetched component list, keyed by step id (string). Full
 * FormComponentSchema shape (includes field_schema), same as getSectionComponents(). */
export interface FullConfigStep {
  section_id: number;
  section_code: string;
  section_name: string;
  components: FormComponent[];
}

interface GetFullConfigResponse {
  application_type_id: number;
  steps: Record<string, FullConfigStep>;
}

// ─── Request payloads ──────────────────────────────────────────────────────────

export interface UpdateCoverageTemplatePayload {
  name?: string;
  description?: string | undefined;
  enabled_components?: number[];
  section_config?: SectionConfig;
  available_coverages?: string[];
  category?: string | undefined;
  is_default?: boolean;
}

// ─── API ──────────────────────────────────────────────────────────────────────

export const commercialWizardApi = {
  getCoverageTemplates(params: { is_active?: boolean } = {}) {
    return api.get<GetCoverageTemplatesResponse>("/template-management/coverage-templates", {
      params,
    });
  },

  getCoverageTemplate(id: number) {
    return api.get<CoverageTemplate>(`/template-management/coverage-templates/${id}`);
  },

  getSections(params: { is_active?: boolean } = {}) {
    return api.get<GetSectionsResponse>("/template-management/coverage-sections", { params });
  },

  getSectionComponents(stepId: number) {
    return api.get<GetSectionComponentsResponse>(
      `/template-management/coverage-sections/${stepId}/form-components`,
    );
  },

  /** All steps' components in one call — avoids the N+1 pattern of calling
   * getSectionComponents() once per step on every wizard page load. */
  getFullConfig(applicationTypeId: number) {
    return api.get<GetFullConfigResponse>(
      `/template-management/coverage-templates/${applicationTypeId}/full-config`,
    );
  },

  createCoverageTemplate(formData: FormData) {
    return api.post<CoverageTemplate>("/template-management/coverage-templates", formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });
  },

  /** Validate complete form_data against every required section for this coverage template. */
  validateApplication(applicationTypeId: number, formData: Record<string, any>) {
    return api
      .post<{ is_valid: boolean; errors_by_section: Record<string, string[]> }>(
        `/template-management/validate/coverage-template/${applicationTypeId}`,
        formData,
      )
      .then((r) => r.data);
  },

  updateCoverageTemplate(id: number, data: UpdateCoverageTemplatePayload) {
    return api.put<CoverageTemplate>(`/template-management/coverage-templates/${id}`, data);
  },

  deleteCoverageTemplate(id: number) {
    return api.delete(`/template-management/coverage-templates/${id}`);
  },

  generatePlaceholderReference(id: number) {
    return api.get<ArrayBuffer>(
      `/template-management/coverage-templates/${id}/placeholder-reference`,
      { responseType: "arraybuffer" },
    );
  },

  updateSection(id: number, data: Partial<RawStep>) {
    return api.put(`/template-management/coverage-sections/${id}`, data);
  },

  createSection(data: Partial<RawStep>) {
    return api.post<RawStep>("/template-management/coverage-sections", data);
  },

  deleteSection(id: number) {
    return api.delete(`/template-management/coverage-sections/${id}`);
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

  /** Hard-delete a form component — permanent, removes all step links. */
  permanentlyDeleteSectionLibraryItem(id: number) {
    return api.delete(`/template-management/section-library/${id}/permanent`);
  },

  /** Alias for getSectionLibraryList — used by admin dashboard stats. */
  getComponents(
    params: { section_type?: string; is_active?: boolean; page?: number; per_page?: number } = {},
  ) {
    return api.get<SectionLibraryListResponse>("/template-management/section-library", { params });
  },

  // ─── Step ↔ FormComponent linking ────────────────────────────────────────

  /** Link a FormComponent (section) to a TemplateSection. */
  linkComponent(
    stepId: number,
    sectionId: number,
    config: {
      order_position?: number;
      is_required?: boolean;
      conditional_logic?: ConditionalLogic | null;
    } = {},
  ) {
    return api.post(
      `/template-management/coverage-sections/${stepId}/form-components/${sectionId}`,
      config,
    );
  },

  /** Unlink a FormComponent (section) from a TemplateSection. */
  unlinkComponent(stepId: number, sectionId: number) {
    return api.delete(
      `/template-management/coverage-sections/${stepId}/form-components/${sectionId}`,
    );
  },

  /** Alias for updateSectionLibraryItem — used by StepBuilder. */
  updateComponent(id: number, data: Partial<FormComponent>) {
    return api.put<FormComponent>(`/template-management/section-library/${id}`, data);
  },

  /** Alias for createSectionLibraryItem — used by StepBuilder. */
  createComponent(data: Partial<FormComponent>) {
    return api.post<FormComponent>("/template-management/section-library", data);
  },
};
