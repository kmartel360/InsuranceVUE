import { api } from "@/services/api";

export interface GitHubCopilotStatus {
  configured: boolean;
  connected: boolean;
  username: string | null;
  connected_at: string | null;
}

export const githubCopilotApi = {
  getStatus(): Promise<{ data: GitHubCopilotStatus }> {
    return api.get("/copilot/github/status");
  },

  getConnectUrl(): Promise<{ data: { auth_url: string } }> {
    return api.get("/copilot/github/connect-url");
  },

  disconnect(): Promise<void> {
    return api.delete("/copilot/github/disconnect");
  },
};