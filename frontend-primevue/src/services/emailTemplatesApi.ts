import { api } from "@/services/api";
import type { components } from "@/api/generated/schema";

export type EmailTemplate = Omit<components["schemas"]["EmailTemplateResponse"], "id"> & {
  id?: number;
};
export type TemplateVariable = components["schemas"]["TemplateVariableResponse"];
export type AvailableVariables = Record<string, TemplateVariable[]>;
export type PreviewResult = components["schemas"]["EmailTemplatePreviewResponse"];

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
