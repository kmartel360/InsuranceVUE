import { api } from "@/services/api";

export interface EmailTemplate {
  key: string;
  name: string;
  subject: string;
  body: string;
  is_system: boolean;
  created_at: string | null;
  updated_at: string | null;
}

export interface TemplateVariable {
  variable: string; // Already includes curly braces: e.g. "{customer_code}"
  field_name: string;
  description: string;
  type: string;
}

export interface AvailableVariables {
  [group: string]: TemplateVariable[];
}

export interface PreviewResult {
  subject: string;
  body: string;
  using_sample_data: boolean;
}

export const emailTemplatesApi = {
  getAll: (params?: { page?: number; per_page?: number }) =>
    api.get<{ data: EmailTemplate[]; total: number; page: number; per_page: number }>(
      "/email-templates",
      { params },
    ),

  getByKey: (key: string) => api.get<EmailTemplate>(`/email-templates/${key}`),

  create: (data: { key: string; name: string; subject?: string; body?: string }) =>
    api.post<EmailTemplate>("/email-templates", data),

  update: (key: string, data: Partial<Pick<EmailTemplate, "name" | "subject" | "body">>) =>
    api.put<EmailTemplate>(`/email-templates/${key}`, data),

  delete: (key: string) => api.delete<{ message: string }>(`/email-templates/${key}`),

  reset: (key: string) => api.post<EmailTemplate>(`/email-templates/${key}/reset`),

  getAvailableVariables: () =>
    api.get<{ data: AvailableVariables }>("/email-templates/available-variables"),

  preview: (
    key: string,
    data: { customer_code?: string; policy_id?: number; use_sample_data?: boolean },
  ) => api.post<PreviewResult>(`/email-templates/${key}/preview`, data),

  send: (data: { to_email: string; subject: string; body: string; customer_code?: string }) =>
    api.post<{ message: string }>("/email-templates/send", data),
};
