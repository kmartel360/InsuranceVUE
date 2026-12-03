import { api } from "@/services/api";

export interface EmailParsedAttachmentInfo {
  index: number;
  filename: string;
  content_type: string;
  size: number;
  is_inline_signature_image: boolean;
  allowed_for_documents: boolean;
}

export interface EmailAccountPolicyOption {
  id: number;
  policy_number: string | null;
  status: string;
  label: string;
}

export interface EmailAccountMemberOption {
  id: number;
  name: string;
  member_type: string;
  is_primary: boolean;
  emails: string[];
}

export interface EmailAccountEnrichmentContext {
  customer_code: string;
  account_name: string;
  existing_emails: string[];
  policies: EmailAccountPolicyOption[];
  members: EmailAccountMemberOption[];
  missing_emails: string[];
  missing_phones: string[];
  duplicate_log_id: number | null;
  duplicate_logged_at: string | null;
}

export interface EmailAccountMatchCandidate extends EmailAccountEnrichmentContext {
  confidence: "high" | "medium" | "context";
  score: number;
  match_reasons: string[];
  matched_policy_id: number | null;
  matched_policy_number: string | null;
}

export interface ParsedEmailPayload {
  from_name: string;
  from_email: string;
  to_emails: string[];
  cc_emails: string[];
  subject: string;
  sent_at: string | null;
  body_text: string;
  message_id: string | null;
  content_hash: string;
  signature_phones: string[];
  attachments: EmailParsedAttachmentInfo[];
}

export interface EmailParseResponse {
  success: boolean;
  parsed: ParsedEmailPayload;
  matches: EmailAccountMatchCandidate[];
}

export interface EmailContactUpdatePayload {
  member_id?: number | null;
  add_email?: string | null;
  email_type?: "primary" | "personal" | "work" | "other";
  add_phone?: string | null;
  phone_type?: "primary" | "mobile" | "work" | "home" | "other";
}

export interface EmailIngestMetadataPayload {
  customer_code: string;
  policy_id?: number | null;
  activity_title?: string | null;
  activity_status?: "closed" | "open";
  activity_priority?: "low" | "medium" | "high" | "urgent";
  follow_up_date?: string | null;
  broker_notes?: string | null;
  selected_attachments?: Array<{ index: number; document_category_id: number }>;
  contact_update?: EmailContactUpdatePayload | null;
  manual_from_email?: string | null;
  manual_from_name?: string | null;
  manual_to_email?: string | null;
  manual_subject?: string | null;
  manual_body_text?: string | null;
  manual_sent_at?: string | null;
}

export interface EmailLogRecord {
  id: number;
  user_id?: number | null;
  customer_code?: string | null;
  policy_id?: number | null;
  activity_id?: number | null;
  direction?: "inbound" | "outbound" | string;
  from_email?: string | null;
  from_name?: string | null;
  sent_at?: string | null;
  raw_filename?: string | null;
  has_raw_file?: boolean;
  delivery_method: string;
  status: string;
  to_email: string;
  cc_emails: string[];
  bcc_emails: string[];
  subject: string;
  body_text: string;
  attachments: Array<{
    filename?: string;
    size?: number;
    document_id?: number | null;
    saved_to_documents?: boolean;
  }>;
  created_at?: string | null;
}

export interface EmailIngestResponse {
  success: boolean;
  email_log: EmailLogRecord;
  activity_id: number;
  saved_documents: Array<{ id: number; filename: string }>;
  contact_enrichment: {
    updated: boolean;
    target: string | null;
    added_email: string | null;
    added_phone: string | null;
  };
}

export function isEmailFilename(filename: string | null | undefined): boolean {
  const lower = (filename ?? "").trim().toLowerCase();
  return lower.endsWith(".eml") || lower.endsWith(".msg");
}

const OUTLOOK_HEADER_COLUMNS = new Set([
  "subject",
  "from",
  "received",
  "size",
  "categories",
  "to",
  "sent",
  "objet",
  "de",
  "reçu",
  "taille",
  "catégories",
  "à",
  "envoyé",
]);

/**
 * Classic Outlook on Windows exposes dragged emails to web browsers only as
 * tab-separated message-list text (e.g. `Subject\tFrom\tSize\tCategories\tReceived\r\n...`)
 * because browsers cannot read OLE `TYMED_ISTORAGE` virtual `.msg` files.
 */
export function looksLikeClassicOutlookDragText(text: string | null | undefined): boolean {
  if (!text) return false;
  const firstLine = text.split(/\r?\n/, 1)[0] ?? "";
  if (!firstLine.includes("\t")) return false;
  const cols = firstLine
    .split("\t")
    .map((c) => c.trim().toLowerCase())
    .filter(Boolean);
  if (cols.length < 2) return false;
  return cols.filter((c) => OUTLOOK_HEADER_COLUMNS.has(c)).length >= 2;
}

export const CLASSIC_OUTLOOK_BROWSER_DROP_HINT =
  "Web browsers cannot read emails dragged directly from Classic Outlook. Drag into the InsureManager desktop app, or save the email as .msg/.eml first.";

export const emailIntakeApi = {
  async parseFile(
    file: File,
    context?: { currentCustomerCode?: string | null; currentQuoteId?: number | null },
  ): Promise<EmailParseResponse> {
    const form = new FormData();
    form.append("file", file);
    if (context?.currentCustomerCode) {
      form.append("current_customer_code", context.currentCustomerCode);
    }
    if (context?.currentQuoteId) {
      form.append("current_quote_id", String(context.currentQuoteId));
    }
    const { data } = await api.post<EmailParseResponse>("/emails/parse", form, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return data;
  },

  async getAccountEnrichment(params: {
    customer_code: string;
    candidate_emails: string[];
    candidate_phones: string[];
    message_id?: string | null;
    content_hash?: string | null;
  }): Promise<EmailAccountEnrichmentContext> {
    const { data } = await api.post<{ success: boolean; data: EmailAccountEnrichmentContext }>(
      "/emails/account-enrichment",
      params,
    );
    return data.data;
  },

  async ingest(metadata: EmailIngestMetadataPayload, file?: File | null): Promise<EmailIngestResponse> {
    const form = new FormData();
    form.append("metadata", JSON.stringify(metadata));
    if (file) {
      form.append("file", file);
    }
    const { data } = await api.post<EmailIngestResponse>("/emails/ingest", form, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return data;
  },

  async getByActivity(activityId: number): Promise<EmailLogRecord | null> {
    const { data } = await api.get<{ success: boolean; email_log: EmailLogRecord | null }>(
      `/emails/by-activity/${activityId}`,
    );
    return data.email_log ?? null;
  },

  async downloadRaw(emailLogId: number): Promise<Blob> {
    const { data } = await api.get<Blob>(`/emails/${emailLogId}/raw`, {
      responseType: "blob",
    });
    return data;
  },
};
