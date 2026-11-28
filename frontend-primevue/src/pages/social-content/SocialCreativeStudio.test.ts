import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import SocialCreativeStudio from "./SocialCreativeStudio.vue";

const mocks = vi.hoisted(() => ({
  getBranding: vi.fn(), saveBranding: vi.fn(), generateImage: vi.fn(), uploadAsset: vi.fn(), toast: vi.fn(),
}));
vi.mock("@/services/socialContentApi", () => ({
  socialContentApi: mocks,
  socialAssetUrl: (asset: { content_url: string }) => asset.content_url,
}));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toast }) }));
const profile = {
  business_name: "All-Risks", broker_name: "Kevin Martel", tagline: "Protect what matters most.",
  phone: "", email: "", website: "", primary_color: "#152638", secondary_color: "#009ddc",
  guidelines: "Realistic Ontario photography", logo_asset_id: null,
};
let wrapper: VueWrapper;
function button(label: string) {
  return wrapper.findAllComponents(Button).find((component) => component.props("label") === label)!;
}
beforeEach(async () => {
  vi.clearAllMocks();
  mocks.getBranding.mockResolvedValue({ ...profile });
  mocks.saveBranding.mockImplementation(async (payload) => payload);
  mocks.generateImage.mockResolvedValue({ image_base64: "AQID", mime_type: "image/png", width: 1080, height: 1350 });
  mocks.uploadAsset.mockResolvedValue({ id: 33 });
  wrapper = mount(SocialCreativeStudio, {
    props: { assets: [] },
    global: { plugins: [PrimeVue], stubs: { Select: true, SelectButton: true, Checkbox: true } },
  });
  await flushPromises();
});
afterEach(() => wrapper.unmount());

describe("Social creative studio", () => {
  it("loads and saves per-user branding", async () => {
    expect(wrapper.find<HTMLInputElement>("#brand-business_name").element.value).toBe("All-Risks");
    await wrapper.find("#brand-tagline").setValue("Coverage conversations that matter");
    await button("Save Branding").trigger("click");
    await flushPromises();
    expect(mocks.saveBranding).toHaveBeenCalledWith(expect.objectContaining({ tagline: "Coverage conversations that matter" }));
  });

  it("previews an image without saving until the user approves it", async () => {
    await wrapper.find("#image-brief").setValue("An Ontario home on a clear winter morning");
    await button("Generate Image").trigger("click");
    await flushPromises();
    expect(mocks.generateImage).toHaveBeenCalledWith({ prompt: "An Ontario home on a clear winter morning", format: "portrait", apply_branding: true });
    expect(wrapper.find('img[alt="Generated campaign preview"]').attributes("src")).toBe("data:image/png;base64,AQID");
    expect(mocks.uploadAsset).not.toHaveBeenCalled();
    await wrapper.find("#generated-alt").setValue("A snow-covered home");
    await button("Save to Library").trigger("click");
    await flushPromises();
    expect(mocks.uploadAsset).toHaveBeenCalledWith(expect.any(File), "A snow-covered home");
    expect(wrapper.emitted("saved")).toHaveLength(1);
    expect((button("Saved to Library").element as HTMLButtonElement).disabled).toBe(true);

    await wrapper.find('button[aria-label="Expand generated campaign preview"]').trigger("click");
    await flushPromises();
    const expanded = document.body.querySelector<HTMLImageElement>(".social-content-asset-expanded");
    expect(expanded?.getAttribute("src")).toBe("data:image/png;base64,AQID");
  });

  it("preserves the brief and reports unavailable image-model access", async () => {
    mocks.generateImage.mockRejectedValue({ response: { data: { error: "Image-model access is unavailable" } } });
    await wrapper.find("#image-brief").setValue("An Ontario home on a clear winter morning");
    await button("Generate Image").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("Image-model access is unavailable");
    expect(wrapper.find<HTMLTextAreaElement>("#image-brief").element.value).toContain("Ontario home");
    expect(mocks.uploadAsset).not.toHaveBeenCalled();
  });
});