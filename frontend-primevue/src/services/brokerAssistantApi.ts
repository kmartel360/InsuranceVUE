import { api } from "@/services/api";

export interface BrokerAssistantManualInfo {
  manual_id?: number | null;
  carrier: string;
  line_category?: string;
  line_category_label?: string;
  title?: string;
  edition?: string | null;
  filename: string;
  page_count: number;
}

export interface BrokerAssistantStatus {
  configured: boolean;
  key_source: "user" | "server" | "none";
  model: string;
  manuals: BrokerAssistantManualInfo[];
}

export interface BrokerAssistantMessage {
  role: "user" | "assistant";
  content: string;
}

export interface BrokerAssistantPageContextInput {
  route_name?: string | null;
  route_path?: string | null;
  customer_code?: string | null;
  quote_id?: number | null;
}

export type BrokerAssistantMode = "auto" | "underwriting" | "page_context" | "general";

export interface BrokerAssistantChatRequest {
  messages: BrokerAssistantMessage[];
  mode?: BrokerAssistantMode;
  carriers?: string[];
  line_categories?: string[];
  include_page_context?: boolean;
  include_correspondence?: boolean;
  page_context?: BrokerAssistantPageContextInput | null;
}

export interface BrokerAssistantCitation {
  manual_id?: number | null;
  carrier: string;
  line_category?: string;
  line_category_label?: string;
  title?: string;
  filename: string;
  page: number;
  excerpt: string;
  score: number;
}

export interface BrokerAssistantCorrespondenceCitation {
  kind: "inbound_email" | "outbound_email" | "activity";
  id: number;
  activity_id?: number | null;
  date?: string | null;
  title: string;
  excerpt: string;
  score: number;
}

export interface BrokerAssistantPageContextSummary {
  customer_code: string;
  customer_type?: string | null;
  quote_id?: number | null;
  active_policy_label?: string | null;
  active_insurer?: string | null;
  pii_redacted: boolean;
}

export interface BrokerAssistantUsage {
  prompt_tokens?: number | null;
  output_tokens?: number | null;
  total_tokens?: number | null;
}

export interface BrokerAssistantChatResponse {
  reply: string;
  model: string;
  key_source: "user" | "server" | "none";
  citations: BrokerAssistantCitation[];
  correspondence_citations?: BrokerAssistantCorrespondenceCitation[];
  correspondence_searched?: boolean;
  page_context_used?: BrokerAssistantPageContextSummary | null;
  manuals_searched: boolean;
  usage: BrokerAssistantUsage;
}

interface Envelope<T> {
  success: boolean;
  data: T;
  error?: string;
  message?: string;
}

export async function getBrokerAssistantStatus(): Promise<BrokerAssistantStatus> {
  const { data } = await api.get<Envelope<BrokerAssistantStatus>>("/assistant/status");
  return data.data;
}

export async function sendBrokerAssistantChat(
  payload: BrokerAssistantChatRequest,
): Promise<BrokerAssistantChatResponse> {
  const { data } = await api.post<Envelope<BrokerAssistantChatResponse>>(
    "/assistant/chat",
    payload,
  );
  return data.data;
}

export async function viewBrokerAssistantManualPdf(manualId: number): Promise<Blob> {
  const { data } = await api.get<Blob>(`/assistant/manuals/${manualId}/view`, {
    responseType: "blob",
  });
  return data;
}
