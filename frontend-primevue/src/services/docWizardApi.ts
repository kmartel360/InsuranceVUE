import { api } from "@/services/api";

export interface DocWizardField {
  key: string;
  label: string;
  type: "text" | "number" | "currency" | "textarea" | "date" | "select" | "checkbox" | "switch" | "radio";
  required?: boolean;
  placeholder?: string;
  helper?: string;
  options?: string[];
}

export interface DocWizardStep {
  title: string;
  fields: DocWizardField[];
}

export interface DocWizardConfig {
  steps: DocWizardStep[];
}

export interface DocWizardTemplate {
  id: number;
  name: string;
  description: string | null;
  original_filename: string;
  file_size: number | null;
  placeholders: string[];
  wizard_config: DocWizardConfig;
  is_active: boolean;
  uploaded_by: string | null;
  created_at: string;
  updated_at: string;
}

async function list(): Promise<DocWizardTemplate[]> {
  const { data } = await api.get("/doc-wizard/templates");
  return data.data ?? [];
}

async function get(id: number): Promise<DocWizardTemplate> {
  const { data } = await api.get(`/doc-wizard/templates/${id}`);
  return data.data;
}

async function upload(file: File, name: string, description?: string): Promise<DocWizardTemplate> {
  const form = new FormData();
  form.append("file", file);
  form.append("name", name);
  if (description) form.append("description", description);
  const { data } = await api.post("/doc-wizard/templates", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data.data;
}

async function update(
  id: number,
  payload: { name?: string; description?: string; is_active?: boolean; wizard_config?: DocWizardConfig },
): Promise<DocWizardTemplate> {
  const { data } = await api.put(`/doc-wizard/templates/${id}`, payload);
  return data.data;
}

async function del(id: number): Promise<void> {
  await api.delete(`/doc-wizard/templates/${id}`);
}

async function generate(id: number, formData: Record<string, unknown>): Promise<Blob> {
  const { data } = await api.post(
    `/doc-wizard/templates/${id}/generate`,
    { form_data: formData },
    { responseType: "blob" },
  );
  return data;
}

export const docWizardApi = { list, get, upload, update, del, generate };
