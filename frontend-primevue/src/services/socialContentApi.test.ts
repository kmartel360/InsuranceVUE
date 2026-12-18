import { afterEach, describe, expect, it } from "vite-plus/test";
import { api } from "./api";
import { socialAssetUrl, type SocialContentAsset } from "./socialContentApi";

function makeAsset(content_url: string): SocialContentAsset {
  return {
    id: 8,
    content_url,
    original_filename: "test.png",
    mime_type: "image/png",
    width: 1080,
    height: 1080,
    size_bytes: 1024,
    alt_text: "",
    created_at: "2026-01-01T00:00:00Z",
  };
}

describe("socialAssetUrl", () => {
  const originalBaseURL = api.defaults.baseURL;

  afterEach(() => {
    if (originalBaseURL !== undefined) api.defaults.baseURL = originalBaseURL;
    else delete api.defaults.baseURL;
  });

  it("resolves relative /api baseURL against window.location.origin without throwing", () => {
    api.defaults.baseURL = "/api";
    expect(socialAssetUrl(makeAsset("/api/social-content/assets/8/content"))).toBe(
      `${window.location.origin}/api/social-content/assets/8/content`,
    );
  });

  it("resolves absolute API baseURL against the remote origin", () => {
    api.defaults.baseURL = "https://backend.example.com/api";
    expect(socialAssetUrl(makeAsset("/api/social-content/assets/8/content"))).toBe(
      "https://backend.example.com/api/social-content/assets/8/content",
    );
  });
});
