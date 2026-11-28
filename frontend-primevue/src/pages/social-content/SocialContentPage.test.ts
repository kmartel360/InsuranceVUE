import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import ConfirmationService from "primevue/confirmationservice";
import Button from "primevue/button";
import SocialContentPage from "./SocialContentPage.vue";

const mocks = vi.hoisted(() => ({
  listAssets: vi.fn(),
  listDrafts: vi.fn(),
  uploadAsset: vi.fn(),
  importStarterPack: vi.fn(),
  deleteAsset: vi.fn(),
  createDraft: vi.fn(),
  updateDraft: vi.fn(),
  deleteDraft: vi.fn(),
  markPublished: vi.fn(),
  generateCampaignCopy: vi.fn(),
  generateImage: vi.fn(),
  getBranding: vi.fn(),
  listBufferChannels: vi.fn(),
  getBufferSchedule: vi.fn(),
  sendToBuffer: vi.fn(),
  syncBufferStatus: vi.fn(),
  getGeminiStatus: vi.fn(),
  routerPush: vi.fn(),
  toast: vi.fn(),
  confirm: vi.fn(),
}));
vi.mock("@/services/socialContentApi", () => ({
  socialContentApi: {
    listAssets: mocks.listAssets,
    listDrafts: mocks.listDrafts,
    uploadAsset: mocks.uploadAsset,
    importStarterPack: mocks.importStarterPack,
    deleteAsset: mocks.deleteAsset,
    createDraft: mocks.createDraft,
    updateDraft: mocks.updateDraft,
    deleteDraft: mocks.deleteDraft,
    markPublished: mocks.markPublished,
    generateCampaignCopy: mocks.generateCampaignCopy,
    generateImage: mocks.generateImage,
    getBranding: mocks.getBranding,
    listBufferChannels: mocks.listBufferChannels,
    getBufferSchedule: mocks.getBufferSchedule,
    sendToBuffer: mocks.sendToBuffer,
    syncBufferStatus: mocks.syncBufferStatus,
  },
  socialAssetUrl: (asset: { content_url: string }) => asset.content_url,
}));
vi.mock("@/services/socialIntegrationsApi", () => ({
  socialIntegrationsApi: {
    getGeminiStatus: mocks.getGeminiStatus,
  },
}));
vi.mock("vue-router", () => ({ useRouter: () => ({ push: mocks.routerPush }) }));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toast }) }));
vi.mock("primevue/useconfirm", () => ({ useConfirm: () => ({ require: mocks.confirm }) }));

let wrapper: VueWrapper;
const emptyPage = { data: [], total: 0, page: 1, pages: 0 };

class ResizeObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}

const componentStubs = {
  SocialCreativeStudio: true,
  Tabs: { template: "<div><slot /></div>", props: ["value"] },
  TabList: { template: "<div><slot /></div>" },
  Tab: { template: "<button type='button'><slot /></button>", props: ["value"] },
  TabPanels: { template: "<div><slot /></div>" },
  TabPanel: { template: "<section><slot /></section>", props: ["value"] },
};

beforeEach(() => {
  vi.clearAllMocks();
  vi.stubGlobal("ResizeObserver", ResizeObserverStub);
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  mocks.listAssets.mockResolvedValue(emptyPage);
  mocks.listDrafts.mockResolvedValue(emptyPage);
  mocks.getBranding.mockResolvedValue({
    business_name: "All-Risks",
    broker_name: "Kevin Martel",
    tagline: "Protect what matters most.",
    email: "",
    phone: "",
    website: "",
    primary_color: "#152638",
    secondary_color: "#009ddc",
    guidelines: "",
    logo_asset_id: null,
  });
  mocks.getGeminiStatus.mockResolvedValue({
    data: {
      configured: true,
      connected: true,
      source: "user",
      connected_at: "2026-11-27T10:00:00Z",
      text_model: "gemini-3.8-flash",
      image_model: "gemini-nano-banana-2.1",
    },
  });
  mocks.listBufferChannels.mockResolvedValue({
    connected: true,
    organization_name: "Martel Insurance",
    publish_now_enabled: false,
    channels: [
      {
        id: "ch_fb_1",
        name: "All-Risks Facebook",
        service: "facebook",
        organization_id: "org_1",
        organization_name: "Martel Insurance",
      },
      {
        id: "ch_ig_1",
        name: "All-Risks Instagram",
        service: "instagram",
        organization_id: "org_1",
        organization_name: "Martel Insurance",
      },
    ],
  });
  mocks.getBufferSchedule.mockResolvedValue({
    connected: true,
    organization_name: "Martel Insurance",
    publish_now_enabled: false,
    channels: [
      {
        id: "ch_fb_1",
        name: "All-Risks Facebook",
        service: "facebook",
        organization_id: "org_1",
        organization_name: "Martel Insurance",
      },
      {
        id: "ch_ig_1",
        name: "All-Risks Instagram",
        service: "instagram",
        organization_id: "org_1",
        organization_name: "Martel Insurance",
      },
    ],
    posts: [
      {
        id: "buf_sched_1",
        channel_id: "ch_fb_1",
        channel_name: "All-Risks Facebook",
        service: "facebook",
        status: "scheduled",
        text: "Scheduled winter storm reminder from Buffer.",
        due_at: "2026-12-01T15:00:00",
        sent_at: null,
        created_at: "2026-11-28T10:00:00",
        external_link: null,
        assets: [
          {
            thumbnail_url: "https://cdn.example.com/thumb.png",
            full_url: "https://cdn.example.com/full.png",
            mime_type: "image/png",
            alt_text: "Winter house photo",
            width: 1080,
            height: 1350,
          },
        ],
        local_draft_id: null,
        local_draft_title: null,
      },
    ],
    fetched_at: "2026-11-28T14:30:00Z",
  });
  mocks.importStarterPack.mockResolvedValue({ imported: 12, skipped: 0 });
  mocks.uploadAsset.mockResolvedValue({ id: 2, original_filename: "asset.png" });
  mocks.createDraft.mockResolvedValue({
    id: 3,
    title: "Roofing operations review",
    caption: "Questions about your business insurance?",
    platforms: ["facebook"],
    status: "draft",
    asset: null,
  });
  mocks.updateDraft.mockResolvedValue({ id: 3 });
  mocks.deleteDraft.mockResolvedValue(undefined);
  mocks.deleteAsset.mockResolvedValue(undefined);
  mocks.markPublished.mockResolvedValue({ id: 3, status: "published" });
  mocks.generateCampaignCopy.mockResolvedValue({
    title: "Protect your home before winter",
    caption: "Talk with your broker about preparing your home coverage for winter.",
  });
  mocks.generateImage.mockResolvedValue({
    image_base64: "AQID",
    mime_type: "image/png",
    width: 1080,
    height: 1350,
  });
  mocks.sendToBuffer.mockResolvedValue({
    draft: { id: 10, status: "ready" },
    deliveries: [
      {
        id: 1,
        channel_id: "ch_fb_1",
        channel_name: "All-Risks Facebook",
        service: "facebook",
        buffer_post_id: "buf_1",
        mode: "draft",
        status: "draft",
      },
    ],
    errors: [],
  });
  mocks.syncBufferStatus.mockResolvedValue({ id: 10, status: "published" });
  wrapper = mount(SocialContentPage, {
    global: { plugins: [PrimeVue, ConfirmationService], stubs: componentStubs },
  });
});

afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});

function button(label: string) {
  return wrapper.findAllComponents(Button).find((component) => component.props("label") === label)!;
}

describe("Social Content workspace (Gemini + Buffer Studio)", () => {
  it("loads drafts, assets, Gemini status, and Buffer channels into the KPI strip", async () => {
    await flushPromises();
    expect(mocks.listDrafts).toHaveBeenCalledOnce();
    expect(mocks.listAssets).toHaveBeenCalledOnce();
    expect(mocks.listBufferChannels).toHaveBeenCalledOnce();
    expect(mocks.getGeminiStatus).toHaveBeenCalledOnce();
    expect(wrapper.text()).toContain("No posts in this view");
    expect(wrapper.text()).toContain("2 channels");
    expect(wrapper.text()).toContain("Safe mode (Publish Now off)");
    expect(wrapper.text()).toContain("gemini-3.8-flash");
  });

  it("shows a setup banner when Gemini or Buffer is not connected", async () => {
    mocks.getGeminiStatus.mockResolvedValue({
      data: {
        configured: true,
        connected: false,
        source: "none",
        connected_at: null,
        text_model: "gemini-2.5-flash",
        image_model: "gemini-2.5-flash-image",
      },
    });
    wrapper.unmount();
    wrapper = mount(SocialContentPage, {
      global: { plugins: [PrimeVue, ConfirmationService], stubs: componentStubs },
    });
    await flushPromises();
    expect(wrapper.text()).toContain("Setup needed:");
    expect(wrapper.text()).toContain("Configure in Integrations");
  });

  it("creates a Facebook post draft in Gemini Studio without invoking publishing", async () => {
    await flushPromises();
    await wrapper.find("#social-post-title").setValue("Roofing operations review");
    await wrapper.find("#social-post-caption").setValue("Questions about your business insurance?");
    await flushPromises();
    await button("Save Draft").trigger("click");
    await flushPromises();
    expect(mocks.createDraft).toHaveBeenCalledWith(
      expect.objectContaining({
        title: "Roofing operations review",
        caption: "Questions about your business insurance?",
        platforms: ["facebook"],
        status: "draft",
      }),
    );
    expect(mocks.markPublished).not.toHaveBeenCalled();
  });

  it("uses Google Gemini to fill editable studio fields and live preview without saving automatically", async () => {
    await flushPromises();
    await wrapper.find("#gemini-campaign-brief").setValue(
      "Encourage homeowners to review seasonal risks",
    );
    await flushPromises();
    await button("Generate Draft").trigger("click");
    await flushPromises();

    expect(mocks.generateCampaignCopy).toHaveBeenCalledWith({
      brief: "Encourage homeowners to review seasonal risks",
      audience: "home",
      platforms: ["facebook"],
      tone: "professional",
    });
    expect((wrapper.find("#social-post-title").element as HTMLInputElement).value).toBe(
      "Protect your home before winter",
    );
    expect((wrapper.find("#social-post-caption").element as HTMLTextAreaElement).value).toBe(
      "Talk with your broker about preparing your home coverage for winter.",
    );
    expect(wrapper.text()).toContain("Talk with your broker about preparing your home coverage");
    expect(mocks.createDraft).not.toHaveBeenCalled();
  });

  it("sends a draft to Buffer in safe draft mode without exposing Publish Now", async () => {
    const sampleDraft = {
      id: 10,
      title: "Winter home checklist",
      caption: "Check your pipes and talk to your broker.",
      platforms: ["facebook"],
      status: "ready",
      published_at: null,
      published_url: null,
      created_at: "2026-11-26T12:00:00Z",
      updated_at: "2026-11-26T12:00:00Z",
      asset: null,
      buffer_deliveries: [],
    };
    mocks.listDrafts.mockResolvedValue({ ...emptyPage, total: 1, data: [sampleDraft] });
    wrapper.unmount();
    wrapper = mount(SocialContentPage, {
      global: { plugins: [PrimeVue, ConfirmationService], stubs: componentStubs },
    });
    await flushPromises();

    await wrapper.find('button[aria-label="Send to Buffer"]').trigger("click");
    await flushPromises();
    expect(document.body.textContent).toContain("Immediate publishing (Publish Now) is disabled");
    expect(document.body.textContent).toContain("All-Risks Facebook");

    await button("Send to Buffer").trigger("click");
    await flushPromises();
    expect(mocks.sendToBuffer).toHaveBeenCalledWith(10, {
      channel_ids: ["ch_fb_1"],
      mode: "draft",
      due_at: null,
    });
  });

  it("imports the Attempt 5 starter assets", async () => {
    await flushPromises();
    await button("Import Attempt 5").trigger("click");
    await flushPromises();
    expect(mocks.importStarterPack).toHaveBeenCalledOnce();
    expect(mocks.listAssets).toHaveBeenCalledTimes(2);
    expect(mocks.toast).toHaveBeenCalledWith(
      expect.objectContaining({ summary: "Attempt 5 assets imported" }),
    );
  });

  it("opens a full-size, uncropped asset preview with image details", async () => {
    const asset = {
      id: 8,
      original_filename: "attempt-five.png",
      mime_type: "image/png",
      size_bytes: 256000,
      width: 1200,
      height: 1500,
      alt_text: "A home protected from a storm",
      created_at: "2026-10-01T12:00:00Z",
      content_url: "/api/social-content/assets/8/content",
    };
    mocks.listAssets.mockResolvedValue({
      ...emptyPage,
      total: 1,
      data: [asset],
    });
    await button("Import Attempt 5").trigger("click");
    await flushPromises();
    await wrapper.find('button[aria-label="Expand attempt-five.png"]').trigger("click");
    await flushPromises();

    const preview = document.body.querySelector<HTMLImageElement>(".social-content-asset-expanded");
    expect(preview?.getAttribute("src")).toBe("/api/social-content/assets/8/content");
    expect(preview?.getAttribute("alt")).toBe("A home protected from a storm");
    expect(document.body.textContent).toContain("1200 × 1500 px");
  });

  it("uploads a selected image with its optional alt text", async () => {
    await flushPromises();
    await wrapper.find("#social-asset-alt").setValue("A roofing crew on a residential roof");
    const input = wrapper.find('input[type="file"]');
    const file = new File([new Uint8Array([1, 2, 3])], "roofing.png", { type: "image/png" });
    Object.defineProperty(input.element, "files", { value: [file], configurable: true });
    await input.trigger("change");
    await flushPromises();
    expect(mocks.uploadAsset).toHaveBeenCalledWith(file, "A roofing crew on a residential roof");
    expect(mocks.listAssets).toHaveBeenCalledTimes(2);
  });

  it("displays the live Buffer schedule and pops full-size images when clicked", async () => {
    await flushPromises();
    expect(mocks.getBufferSchedule).toHaveBeenCalled();
    expect(wrapper.text()).toContain("Scheduled winter storm reminder from Buffer.");

    await wrapper.find('button[aria-label="Expand Buffer post image 1"]').trigger("click");
    await flushPromises();

    const preview = document.body.querySelector<HTMLImageElement>(".social-content-asset-expanded");
    expect(preview?.getAttribute("src")).toBe("https://cdn.example.com/full.png");
    expect(document.body.textContent).toContain("1080 × 1350 px");
  });
});
