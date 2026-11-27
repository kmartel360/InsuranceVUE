import type { components } from "@/api/generated/schema";
import { api } from "@/services/api";

type ApiSchemas = components["schemas"];

export type BufferConnectRequest = ApiSchemas["BufferConnectRequest"];
export type GeminiConnectRequest = ApiSchemas["GeminiConnectRequest"];
export type BufferChannelResponse = ApiSchemas["BufferChannelResponse"];
export type BufferIntegrationStatusResponse = ApiSchemas["BufferIntegrationStatusResponse"];
export type GeminiIntegrationStatusResponse = ApiSchemas["GeminiIntegrationStatusResponse"];

export interface BufferChannel {
  id: string;
  name: string;
  service: string;
  organization_id: string | null;
  organization_name: string | null;
}

export interface BufferIntegrationStatus {
  configured: boolean;
  connected: boolean;
  organization_name: string | null;
  connected_at: string | null;
  publish_now_enabled: boolean;
  channels: BufferChannel[];
  channel_error: string | null;
}

export interface GeminiIntegrationStatus {
  configured: boolean;
  connected: boolean;
  source: GeminiIntegrationStatusResponse["source"];
  connected_at: string | null;
  text_model: string;
  image_model: string;
}

export const socialIntegrationsApi = {
  getBufferStatus(includeChannels = true): Promise<{ data: BufferIntegrationStatus }> {
    return api.get<BufferIntegrationStatus>("/integrations/buffer/status", {
      params: { include_channels: includeChannels },
    });
  },

  connectBuffer(apiKey: string): Promise<{ data: BufferIntegrationStatus }> {
    const payload: BufferConnectRequest = { api_key: apiKey };
    return api.post<BufferIntegrationStatus>("/integrations/buffer/connect", payload);
  },

  disconnectBuffer(): Promise<void> {
    return api
      .delete<ApiSchemas["MessageResponse"]>("/integrations/buffer/disconnect")
      .then(() => undefined);
  },

  getGeminiStatus(): Promise<{ data: GeminiIntegrationStatus }> {
    return api.get<GeminiIntegrationStatus>("/integrations/gemini/status");
  },

  connectGemini(apiKey: string): Promise<{ data: GeminiIntegrationStatus }> {
    const payload: GeminiConnectRequest = { api_key: apiKey };
    return api.post<GeminiIntegrationStatus>("/integrations/gemini/connect", payload);
  },

  disconnectGemini(): Promise<void> {
    return api
      .delete<ApiSchemas["MessageResponse"]>("/integrations/gemini/disconnect")
      .then(() => undefined);
  },
};
