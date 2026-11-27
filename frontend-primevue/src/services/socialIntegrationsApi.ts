import { api } from "@/services/api";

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
  source: "user" | "server" | "none";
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
    return api.post<BufferIntegrationStatus>("/integrations/buffer/connect", {
      api_key: apiKey,
    });
  },

  disconnectBuffer(): Promise<void> {
    return api.delete("/integrations/buffer/disconnect").then(() => undefined);
  },

  getGeminiStatus(): Promise<{ data: GeminiIntegrationStatus }> {
    return api.get<GeminiIntegrationStatus>("/integrations/gemini/status");
  },

  connectGemini(apiKey: string): Promise<{ data: GeminiIntegrationStatus }> {
    return api.post<GeminiIntegrationStatus>("/integrations/gemini/connect", {
      api_key: apiKey,
    });
  },

  disconnectGemini(): Promise<void> {
    return api.delete("/integrations/gemini/disconnect").then(() => undefined);
  },
};
