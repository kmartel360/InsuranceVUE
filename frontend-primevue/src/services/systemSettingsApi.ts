import { api } from "@/services/api";
import type { components } from "@/api/generated/schema";

export type SystemSetting = components["schemas"]["SystemSettingResponse"];
export type SettingsByCategory = Record<string, SystemSetting[]>;
export type SystemSettingsListResponse = components["schemas"]["SystemSettingsGroupedResponse"];
export type SystemSettingUpdatePayload = components["schemas"]["SystemSettingValueRequest"];
export type SystemOperationalStatus = components["schemas"]["SystemOperationalStatusResponse"];

export const systemSettingsApi = {
  /** Fetch all settings grouped by category. */
  async getAll(): Promise<SettingsByCategory> {
    const res = await api.get<SystemSettingsListResponse>("/system-settings");
    return res.data.data;
  },

  /** Fetch settings for a single category (returns flat array). */
  async getCategory(category: string): Promise<SystemSetting[]> {
    const res = await api.get<components["schemas"]["SystemSettingsCategoryResponse"]>(
      "/system-settings",
      { params: { category } },
    );
    return res.data.data;
  },

  /** Update a single setting value by its DB id. */
  async update(id: number, value: unknown): Promise<SystemSetting> {
    const res = await api.put<components["schemas"]["SystemSettingUpdateResponse"]>(
      `/system-settings/${id}`,
      { value } satisfies SystemSettingUpdatePayload,
    );
    return res.data.data;
  },

  /** Clear the server-side in-memory cache. */
  async clearCache(): Promise<void> {
    await api.post("/system-settings/cache/clear");
  },

  /** Fetch the app-wide display timezone (available to any authenticated user, not admin-only). */
  async getTimezone(): Promise<string> {
    const res = await api.get<components["schemas"]["AppTimezoneResponse"]>(
      "/system-settings/timezone",
    );
    return res.data.timezone;
  },

  /** Fetch read-only operational & integration status (admin-only). */
  async getStatus(): Promise<SystemOperationalStatus> {
    const res = await api.get<SystemOperationalStatus>("/system-settings/status");
    return res.data;
  },
};
