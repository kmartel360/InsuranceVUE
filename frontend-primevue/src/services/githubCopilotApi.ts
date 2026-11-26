import { api } from "@/services/api";
import type { components } from "@/api/generated/schema";

export type GitHubCopilotStatus = components["schemas"]["GitHubCopilotStatusResponse"];

export const githubCopilotApi = {
  getStatus(): Promise<{ data: GitHubCopilotStatus }> {
    return api.get<GitHubCopilotStatus>("/copilot/github/status");
  },

  getConnectUrl(): Promise<{ data: components["schemas"]["GitHubCopilotConnectUrlResponse"] }> {
    return api.get<components["schemas"]["GitHubCopilotConnectUrlResponse"]>(
      "/copilot/github/connect-url",
    );
  },

  disconnect(): Promise<void> {
    return api.delete("/copilot/github/disconnect");
  },
};
