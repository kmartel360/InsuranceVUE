import { api } from "@/services/api";
import type { components } from "@/api/generated/schema";

export type SocialPlatform = "facebook" | "instagram";
export type SocialPostStatus = "draft" | "ready" | "scheduled" | "published";
export type BufferDeliveryMode = "draft" | "add_to_queue" | "custom_scheduled";

export type SocialContentAsset = components["schemas"]["SocialContentAssetResponse"];

export interface SocialBufferDelivery {
  id: number;
  channel_id: string;
  channel_name: string;
  service: string;
  buffer_post_id: string | null;
  mode: string;
  status: string;
  due_at: string | null;
  sent_at: string | null;
  external_link: string | null;
  error_message: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface SocialPostDraft {
  id: number;
  title: string;
  caption: string;
  platforms: SocialPlatform[];
  status: SocialPostStatus;
  published_at: string | null;
  published_url: string | null;
  created_at: string | null;
  updated_at: string | null;
  asset: SocialContentAsset | null;
  buffer_deliveries?: SocialBufferDelivery[];
}

export interface SocialContentPage<T> {
  data: T[];
  total: number;
  page: number;
  pages: number;
}

export interface SocialCampaignBrief {
  brief: string;
  audience: "home" | "auto" | "commercial" | "general";
  platforms: SocialPlatform[];
  tone: "professional" | "friendly" | "educational";
}

export interface SocialCampaignCopy {
  title: string;
  caption: string;
}

export interface SocialBufferChannel {
  id: string;
  name: string;
  service: string;
  organization_id: string | null;
  organization_name: string | null;
}

export interface SocialBufferChannelsData {
  connected: boolean;
  organization_name: string | null;
  publish_now_enabled: boolean;
  channels: SocialBufferChannel[];
}

export interface SocialBufferPostAsset {
  thumbnail_url: string;
  full_url: string;
  mime_type: string | null;
  alt_text: string | null;
  width: number | null;
  height: number | null;
}

export interface SocialBufferSchedulePost {
  id: string;
  channel_id: string;
  channel_name: string;
  service: string;
  status: string;
  text: string;
  due_at: string | null;
  sent_at: string | null;
  created_at: string | null;
  external_link: string | null;
  assets: SocialBufferPostAsset[];
  local_draft_id: number | null;
  local_draft_title: string | null;
}

export interface SocialBufferScheduleData {
  connected: boolean;
  organization_name: string | null;
  publish_now_enabled: boolean;
  channels: SocialBufferChannel[];
  posts: SocialBufferSchedulePost[];
  fetched_at: string | null;
}

export interface SocialSendToBufferPayload {
  channel_ids: string[];
  mode: BufferDeliveryMode;
  due_at?: string | null;
}

export interface SocialSendToBufferResult {
  draft: SocialPostDraft;
  deliveries: SocialBufferDelivery[];
  errors: string[];
}

export type SocialBrandProfile = components["schemas"]["SocialBrandProfileResponse"];
export type GeneratedSocialImage = components["schemas"]["GeneratedSocialImageResponse"];

function unwrap<T>(response: { data: { data: T } }): T {
  return response.data.data;
}

export function socialAssetUrl(asset: SocialContentAsset): string {
  const rawBase = api.defaults.baseURL || window.location.origin;
  const base = new URL(rawBase.endsWith("/") ? rawBase : `${rawBase}/`, window.location.origin);
  return new URL(asset.content_url, base).toString();
}

export const socialContentApi = {
  getBranding(): Promise<SocialBrandProfile> {
    return api.get<{ data: SocialBrandProfile }>("/social-content/branding").then(unwrap);
  },

  saveBranding(profile: SocialBrandProfile): Promise<SocialBrandProfile> {
    return api.put<{ data: SocialBrandProfile }>("/social-content/branding", profile).then(unwrap);
  },

  generateImage(payload: {
    prompt: string;
    format: "square" | "portrait";
    apply_branding: boolean;
  }): Promise<GeneratedSocialImage> {
    return api
      .post<{ data: GeneratedSocialImage }>("/social-content/generate-image", payload)
      .then(unwrap);
  },

  listAssets(page = 1, perPage = 50): Promise<SocialContentPage<SocialContentAsset>> {
    return api
      .get<SocialContentPage<SocialContentAsset>>("/social-content/assets", {
        params: { page, per_page: perPage },
      })
      .then((response) => response.data);
  },

  uploadAsset(file: File, altText = ""): Promise<SocialContentAsset> {
    const form = new FormData();
    form.append("file", file);
    if (altText.trim()) form.append("alt_text", altText.trim());
    return api
      .post<{ success: boolean; data: SocialContentAsset }>("/social-content/assets", form)
      .then(unwrap);
  },

  importStarterPack(): Promise<{ imported: number; skipped: number }> {
    return api
      .post<{
        success: boolean;
        data: { imported: number; skipped: number };
      }>("/social-content/assets/import-starter-pack")
      .then(unwrap);
  },

  deleteAsset(id: number): Promise<void> {
    return api.delete(`/social-content/assets/${id}`).then(() => undefined);
  },

  listDrafts(status?: SocialPostStatus): Promise<SocialContentPage<SocialPostDraft>> {
    return api
      .get<SocialContentPage<SocialPostDraft>>("/social-content/drafts", {
        params: status ? { status } : {},
      })
      .then((response) => response.data);
  },

  createDraft(payload: {
    title: string;
    caption: string;
    platforms: SocialPlatform[];
    asset_id: number | null;
    status: "draft" | "ready";
  }): Promise<SocialPostDraft> {
    return api
      .post<{ success: boolean; data: SocialPostDraft }>("/social-content/drafts", payload)
      .then(unwrap);
  },

  updateDraft(
    id: number,
    payload: Partial<{
      title: string;
      caption: string;
      platforms: SocialPlatform[];
      asset_id: number | null;
      status: "draft" | "ready";
    }>,
  ): Promise<SocialPostDraft> {
    return api
      .put<{ success: boolean; data: SocialPostDraft }>(`/social-content/drafts/${id}`, payload)
      .then(unwrap);
  },

  deleteDraft(id: number): Promise<void> {
    return api.delete(`/social-content/drafts/${id}`).then(() => undefined);
  },

  markPublished(id: number, publishedUrl: string | null): Promise<SocialPostDraft> {
    return api
      .post<{ success: boolean; data: SocialPostDraft }>(
        `/social-content/drafts/${id}/mark-published`,
        { published_url: publishedUrl || null },
      )
      .then(unwrap);
  },

  generateCampaignCopy(brief: SocialCampaignBrief): Promise<SocialCampaignCopy> {
    return api
      .post<{ success: boolean; data: SocialCampaignCopy }>("/social-content/generate-copy", brief)
      .then(unwrap);
  },

  listBufferChannels(): Promise<SocialBufferChannelsData> {
    return api
      .get<{ success: boolean; data: SocialBufferChannelsData }>("/social-content/buffer/channels")
      .then(unwrap);
  },

  getBufferSchedule(params?: {
    status?: "all" | "upcoming" | "draft" | "sent";
    channel_id?: string | null;
    limit?: number;
  }): Promise<SocialBufferScheduleData> {
    const query: Record<string, string | number> = {};
    if (params?.status && params.status !== "all") query.status = params.status;
    if (params?.channel_id) query.channel_id = params.channel_id;
    if (params?.limit) query.limit = params.limit;
    return api
      .get<{ success: boolean; data: SocialBufferScheduleData }>("/social-content/buffer/schedule", {
        params: query,
      })
      .then(unwrap);
  },

  sendToBuffer(id: number, payload: SocialSendToBufferPayload): Promise<SocialSendToBufferResult> {
    return api
      .post<{
        success: boolean;
        data: SocialSendToBufferResult;
      }>(`/social-content/drafts/${id}/send-to-buffer`, payload)
      .then(unwrap);
  },

  syncBufferStatus(id: number): Promise<SocialPostDraft> {
    return api
      .post<{ success: boolean; data: SocialPostDraft }>(
        `/social-content/drafts/${id}/sync-buffer-status`,
      )
      .then(unwrap);
  },
};
