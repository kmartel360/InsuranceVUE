import { api } from "@/services/api";
import type { components } from "@/api/generated/schema";

export type SocialPlatform = "facebook" | "instagram";
export type SocialPostStatus = "draft" | "ready" | "published";

export type SocialContentAsset = components["schemas"]["SocialContentAssetResponse"];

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
}

export interface SocialContentPage<T> {
  data: T[];
  total: number;
  page: number;
  pages: number;
}

export interface CopilotCampaignBrief {
  brief: string;
  audience: "home" | "auto" | "commercial" | "general";
  platforms: SocialPlatform[];
  tone: "professional" | "friendly" | "educational";
}

export interface CopilotCampaignCopy {
  title: string;
  caption: string;
}

export type SocialBrandProfile = components["schemas"]["SocialBrandProfileResponse"];
export type GeneratedSocialImage = components["schemas"]["GeneratedSocialImageResponse"];

function unwrap<T>(response: { data: { data: T } }): T {
  return response.data.data;
}

export function socialAssetUrl(asset: SocialContentAsset): string {
  const base = api.defaults.baseURL || window.location.origin;
  return new URL(asset.content_url, `${base.replace(/\/$/, "")}/`).toString();
}

export const socialContentApi = {
  getBranding(): Promise<SocialBrandProfile> {
    return api.get<{ data: SocialBrandProfile }>("/social-content/branding").then(unwrap);
  },

  saveBranding(profile: SocialBrandProfile): Promise<SocialBrandProfile> {
    return api.put<{ data: SocialBrandProfile }>("/social-content/branding", profile).then(unwrap);
  },

  generateImage(payload: { prompt: string; format: "square" | "portrait"; apply_branding: boolean }): Promise<GeneratedSocialImage> {
    return api.post<{ data: GeneratedSocialImage }>("/social-content/generate-image", payload).then(unwrap);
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
      .post<{ success: boolean; data: { imported: number; skipped: number } }>("/social-content/assets/import-starter-pack")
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

  generateCampaignCopy(brief: CopilotCampaignBrief): Promise<CopilotCampaignCopy> {
    return api
      .post<{ success: boolean; data: CopilotCampaignCopy }>("/copilot/github/campaign-copy", brief)
      .then(unwrap);
  },
};
