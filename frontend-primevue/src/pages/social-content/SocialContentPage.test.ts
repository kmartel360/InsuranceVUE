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
  listBufferChannels: vi.fn(),
  sendToBuffer: vi.fn(),
  syncBufferStatus: vi.fn(),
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
    listBufferChannels: mocks.listBufferChannels,
    sendToBuffer: mocks.sendToBuffer,
    syncBufferStatus: mocks.syncBufferStatus,
  },
  socialAssetUrl: (asset: { content_url: string }) => asset.content_url,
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
  mocks.listBufferChannels.mockResolvedValue({
    connected: true,
    organization_name: "Martel Insurance",
    publish_now_enabled: false,
    channels: [
      { id: "ch_fb_1", name: "All-Risks Facebook", service: "facebook", organization_id: "org_1", organization_name: "Martel Insurance" },
      { id: "ch_ig_1", name: "All-Risks Instagram", service: "instagram", organization_id: "org_1", organization_name: "Martel Insurance" },
    ],
  });
  mocks.importStarterPack.mockResolvedValue({ imported: 12, skipped: 0 });
  mocks.uploadAsset.mockResolvedValue({ id: 2, original_filename: "asset.png" });
  mocks.createDraft.mockResolvedValue({ id: 3 });
  mocks.updateDraft.mockResolvedValue({ id: 3 });
  mocks.deleteDraft.mockResolvedValue(undefined);
  mocks.deleteAsset.mockResolvedValue(undefined);
  mocks.markPublished.mockResolvedValue({ id: 3, status: "published" });
  mocks.generateCampaignCopy.mockResolvedValue({
    title: "Protect your home before winter",
    caption: "Talk with your broker about preparing your home coverage for winter.",
  });
  mocks.sendToBuffer.mockResolvedValue({
    draft: { id: 10, status: "ready" },
    deliveries: [{ id: 1, channel_id: "ch_fb_1", channel_name: "All-Risks Facebook", service: "facebook", buffer_post_id: "buf_1", mode: "draft", status: "draft" }],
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

describe("Social Content workspace", () => {
  it("loads private draft, asset, and Buffer channel lists and shows the useful empty state", async () => {
    await flushPromises();
    expect(mocks.listDrafts).toHaveBeenCalledOnce();
    expect(mocks.listAssets).toHaveBeenCalledOnce();
    expect(mocks.listBufferChannels).toHaveBeenCalledOnce();
    expect(wrapper.text()).toContain("No posts in this view");
    expect(wrapper.text()).toContain("Your asset library is empty");
    expect(wrapper.text()).toContain("Buffer: 2 channels");
  });

  it("creates a Facebook post draft without invoking publishing", async () => {
    await flushPromises();
    await button("New Post").trigger("click");
    const title = document.body.querySelector<HTMLInputElement>("#social-post-title")!;
    title.value = "Roofing operations review";
    title.dispatchEvent(new Event("input", { bubbles: true }));
    const caption = document.body.querySelector<HTMLTextAreaElement>("#social-post-caption")!;
    caption.value = "Questions about your business insurance?";
    caption.dispatchEvent(new Event("input", { bubbles: true }));
    await flushPromises();
    await button("Save Draft").trigger("click");
    await flushPromises();
    expect(mocks.createDraft).toHaveBeenCalledWith(expect.objectContaining({
      title: "Roofing operations review",
      caption: "Questions about your business insurance?",
      platforms: ["facebook"],
      status: "draft",
    }));
    expect(mocks.markPublished).not.toHaveBeenCalled();
  });

  it("uses Google Gemini to fill editable post fields without saving automatically", async () => {
    await flushPromises();
    await button("New Post").trigger("click");
    await button("Draft with Gemini").trigger("click");
    const brief = document.body.querySelector<HTMLTextAreaElement>("#gemini-campaign-brief")!;
    brief.value = "Encourage homeowners to review seasonal risks";
    brief.dispatchEvent(new Event("input", { bubbles: true }));
    await flushPromises();
    await button("Generate Draft").trigger("click");
    await flushPromises();

    expect(mocks.generateCampaignCopy).toHaveBeenCalledWith({
      brief: "Encourage homeowners to review seasonal risks",
      audience: "home",
      platforms: ["facebook"],
      tone: "professional",
    });
    expect(document.body.querySelector<HTMLInputElement>("#social-post-title")?.value)
      .toBe("Protect your home before winter");
    expect(document.body.querySelector<HTMLTextAreaElement>("#social-post-caption")?.value)
      .toBe("Talk with your broker about preparing your home coverage for winter.");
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
    expect(mocks.toast).toHaveBeenCalledWith(expect.objectContaining({ summary: "Attempt 5 assets imported" }));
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

  it("offers the asset library tab", async () => {
    await flushPromises();
    expect(wrapper.text()).toContain("Asset Library");
  });
});
