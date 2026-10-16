import { api } from "@/services/api";

// ─── Types ─────────────────────────────────────────────────────────────────

export interface SystemSetting {
  id: number;
  key: string;
  value: string | number | boolean | null;
  value_type: "string" | "int" | "float" | "bool" | "json";
  category: string;
  description: string | null;
  is_editable: boolean;
  created_at: string | null;
  updated_at: string | null;
}

export type SettingsByCategory = Record<string, SystemSetting[]>;

export interface SystemSettingsListResponse {
  data: SettingsByCategory;
  total: number;
  page: number;
  per_page: number;
}

export interface SystemSettingUpdatePayload {
  value: string | number | boolean | null;
}

// ─── API ───────────────────────────────────────────────────────────────────

export const systemSettingsApi = {
  /** Fetch all settings grouped by category. */
  async getAll(): Promise<SettingsByCategory> {
    const res = await api.get<SystemSettingsListResponse>("/system-settings");
    return res.data.data as SettingsByCategory;
  },

  /** Fetch settings for a single category (returns flat array). */
  async getCategory(category: string): Promise<SystemSetting[]> {
    const res = await api.get<{ category: string; data: SystemSetting[]; total: number }>(
      "/system-settings",
      { params: { category } },
    );
    return res.data.data;
  },

  /** Update a single setting value by its DB id. */
  async update(id: number, value: SystemSetting["value"]): Promise<SystemSetting> {
    const res = await api.put<{ message: string; data: SystemSetting }>(`/system-settings/${id}`, {
      value,
    } satisfies SystemSettingUpdatePayload);
    return res.data.data;
  },

  /** Clear the server-side in-memory cache. */
  async clearCache(): Promise<void> {
    await api.post("/system-settings/cache/clear");
  },

  /** Fetch the app-wide display timezone (available to any authenticated user, not admin-only). */
  async getTimezone(): Promise<string> {
    const res = await api.get<{ timezone: string }>("/system-settings/timezone");
    return res.data.timezone;
  },
};
