import { api } from "@/services/api";
import type { components } from "@/api/generated/schema";

export type EmailTemplate = Omit<components["schemas"]["EmailTemplateResponse"], "id"> & {
  id?: number;
};
export type TemplateVariable = components["schemas"]["TemplateVariableResponse"];
export type AvailableVariables = Record<string, TemplateVariable[]>;
export type PreviewResult = components["schemas"]["EmailTemplatePreviewResponse"];
export type EmailCategory =
  | "general"
  | "renewal"
  | "quote_proposal"
  | "prospect_xdate"
  | "policy_servicing"
  | "cross_sell";
export type EmailCategoryOption = components["schemas"]["EmailCategoryOption"];
export type EmailDeliveryCapabilities =
  components["schemas"]["EmailDeliveryCapabilitiesResponse"];
export type EmailSignatureData = components["schemas"]["EmailSignatureResponse"];
export type EmailLogItem = components["schemas"]["EmailLogItemResponse"];
export type EmailAiAssistRequest = components["schemas"]["EmailAiAssistRequest"];
export type EmailAiAssistResponse = components["schemas"]["EmailAiAssistResponse"];
export type EmailQuoteProposalAttachment =
  components["schemas"]["EmailQuoteProposalAttachment"];
export type EmailSendPayload = components["schemas"]["EmailSendRequest"];
export type EmailExportEmlPayload = components["schemas"]["EmailExportEmlRequest"];
export type EmailLogExternalPayload = components["schemas"]["EmailLogExternalRequest"];
export type EmailAdHocRenderPayload = components["schemas"]["EmailAdHocRenderRequest"];
export type EmailMessageResponse = components["schemas"]["EmailMessageResponse"];

export const EMAIL_CATEGORIES: { value: EmailCategory; label: string }[] = [
  { value: "general", label: "General" },
  { value: "renewal", label: "Renewals" },
  { value: "quote_proposal", label: "Quote Proposals" },
  { value: "prospect_xdate", label: "Prospects & X-Dates" },
  { value: "policy_servicing", label: "Policy Servicing" },
  { value: "cross_sell", label: "Cross-Sell & Referrals" },
];

export function buildOutlookWebComposeUrl(params: {
  to?: string;
  cc?: string[];
  bcc?: string[];
  subject?: string;
  body?: string;
}): string {
  const qs = new URLSearchParams();
  if (params.to?.trim()) qs.set("to", params.to.trim());
  if (params.cc?.length) qs.set("cc", params.cc.join(","));
  if (params.bcc?.length) qs.set("bcc", params.bcc.join(","));
  if (params.subject) qs.set("subject", params.subject);
  if (params.body) qs.set("body", params.body);
  return `https://outlook.office.com/mail/deeplink/compose?${qs.toString()}`;
}

export const emailTemplatesApi = {
  getAll: (params?: { page?: number; per_page?: number; category?: EmailCategory | string }) =>
    api.get<{ data: EmailTemplate[]; total: number; page: number; per_page: number }>(
      "/email-templates",
      { params },
    ),

  getByKey: (key: string) => api.get<EmailTemplate>(`/email-templates/${key}`),

  create: (data: {
    key: string;
    name: string;
    category?: EmailCategory;
    subject?: string;
    body?: string;
  }) => api.post<EmailTemplate>("/email-templates", data),

  update: (
    key: string,
    data: Partial<Pick<EmailTemplate, "name" | "subject" | "body">> & {
      category?: EmailCategory;
    },
  ) => api.put<EmailTemplate>(`/email-templates/${key}`, data),

  delete: (key: string) => api.delete<EmailMessageResponse>(`/email-templates/${key}`),

  reset: (key: string) => api.post<EmailTemplate>(`/email-templates/${key}/reset`),

  getAvailableVariables: () =>
    api.get<{ data: AvailableVariables }>("/email-templates/available-variables"),

  getDeliveryCapabilities: () =>
    api.get<EmailDeliveryCapabilities>("/email-templates/delivery-capabilities"),

  getSignature: () => api.get<EmailSignatureData>("/email-templates/signature"),

  updateSignature: (signature: string | null) =>
    api.put<EmailSignatureData>("/email-templates/signature", { signature }),

  preview: (
    key: string,
    data: {
      customer_code?: string | null | undefined;
      policy_id?: number | null | undefined;
      use_sample_data?: boolean | undefined;
      extra_context?: Record<string, unknown> | null | undefined;
      use_branded_html?: boolean | undefined;
    },
  ) => api.post<PreviewResult>(`/email-templates/${key}/preview`, data),

  renderAdHoc: (data: {
    subject?: string;
    body?: string;
    customer_code?: string | null | undefined;
    policy_id?: number | null | undefined;
    use_sample_data?: boolean;
    extra_context?: Record<string, unknown> | null | undefined;
    use_branded_html?: boolean;
  }) => api.post<PreviewResult>("/email-templates/render-ad-hoc", data),

  send: (data: {
    to_email: string;
    subject: string;
    body: string;
    customer_code?: string | null | undefined;
    policy_id?: number | null | undefined;
    template_key?: string | null | undefined;
    cc_emails?: string[];
    bcc_emails?: string[];
    document_ids?: number[];
    quote_proposal?: EmailQuoteProposalAttachment | null | undefined;
    use_branded_html?: boolean;
    log_activity?: boolean;
  }) => api.post<EmailMessageResponse>("/email-templates/send", data),

  exportEml: (data: {
    to_email?: string;
    subject: string;
    body?: string;
    customer_code?: string | null | undefined;
    policy_id?: number | null | undefined;
    template_key?: string | null | undefined;
    cc_emails?: string[];
    bcc_emails?: string[];
    document_ids?: number[];
    quote_proposal?: EmailQuoteProposalAttachment | null | undefined;
    use_branded_html?: boolean;
    log_activity?: boolean;
  }) => api.post<Blob>("/email-templates/export-eml", data, { responseType: "blob" }),

  logExternal: (data: {
    delivery_method: EmailLogExternalPayload["delivery_method"];
    to_email?: string;
    cc_emails?: string[];
    bcc_emails?: string[];
    subject: string;
    body?: string;
    customer_code?: string | null | undefined;
    policy_id?: number | null | undefined;
    template_key?: string | null | undefined;
    attachments?: Array<Record<string, unknown>>;
    log_activity?: boolean;
  }) => api.post<EmailMessageResponse>("/email-templates/log-external", data),

  getHistory: (params?: { customer_code?: string; policy_id?: number; limit?: number }) =>
    api.get<{ data: EmailLogItem[]; total: number }>("/email-templates/history", { params }),

  aiAssist: (data: {
    mode?: EmailAiAssistRequest["mode"];
    instruction?: string;
    subject?: string;
    body?: string;
    category?: EmailAiAssistRequest["category"];
    tone?: EmailAiAssistRequest["tone"];
    customer_code?: string | null | undefined;
    policy_id?: number | null | undefined;
    preserve_variables?: boolean;
  }) => api.post<EmailAiAssistResponse>("/email-templates/ai-assist", data),
};
