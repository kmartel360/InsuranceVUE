import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import AutoComplete from "primevue/autocomplete";
import MergeClientDialog from "./MergeClientDialog.vue";

const mocks = vi.hoisted(() => ({ list: vi.fn(), preview: vi.fn(), merge: vi.fn() }));
vi.mock("@/services/accountsApi", () => ({
  accountsApi: { list: mocks.list, mergePreview: mocks.preview, merge: mocks.merge },
}));
let wrapper: VueWrapper | undefined;
beforeEach(() => {
  vi.stubGlobal(
    "matchMedia",
    vi.fn().mockReturnValue({
      matches: false,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
    }),
  );
});
afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
  vi.unstubAllGlobals();
});

function button(page: VueWrapper, label: string) {
  return page.findAllComponents(Button).find((item) => item.props("label") === label)!;
}

async function openDialog() {
  wrapper = mount(MergeClientDialog, {
    props: { visible: true, targetCode: "111111", targetName: "Target" },
    global: { plugins: [PrimeVue], stubs: { teleport: true } },
  });
  await flushPromises();
  return wrapper;
}

describe("Account merge confirmation", () => {
  it("shows the complete transfer and history rules, then submits the preview fingerprint", async () => {
    mocks.preview.mockResolvedValue({
      target_customer_code: "111111",
      target_name: "Target",
      other_customer_code: "222222",
      other_name: "Source",
      preview_token: "a".repeat(64),
      target_version: 3,
      source_version: 5,
      policies_count: 2,
      events_count: 3,
      activities_count: 0,
      records: [
        { kind: "rewrite_quotes", count: 1, ids_sample: [1] },
        { kind: "documents", count: 4, ids_sample: [2, 3, 4, 5] },
      ],
      member_links_count: 2,
      member_links_duplicate_count: 1,
      member_links_ended_ids: [1],
      member_links_demoted_ids: [2],
      google_links_count: 1,
      google_links_coalesced_ids: [1],
    });
    mocks.merge.mockResolvedValue(undefined);
    const page = await openDialog();
    page.findComponent(AutoComplete).vm.$emit("option-select", {
      value: { label: "Source (222222)", value: "222222" },
    });
    await flushPromises();
    await button(page, "Preview Merge").trigger("click");
    await flushPromises();
    expect(page.text()).toContain("Policy rewrite quotes");
    expect(page.text()).toContain("Documents");
    expect(page.text()).toContain("ended history");
    expect(page.text()).toContain("writing-agent assignments stay unchanged");
    await button(page, "Confirm Merge").trigger("click");
    await flushPromises();
    expect(mocks.merge).toHaveBeenCalledWith("111111", "222222", "a".repeat(64), 3, 5);
    expect(page.emitted("merged")).toHaveLength(1);
  });

  it("surfaces search errors instead of showing an unexplained empty list", async () => {
    mocks.list.mockRejectedValue(new Error("offline"));
    const page = await openDialog();
    page.findComponent(AutoComplete).vm.$emit("complete", { query: "Source" });
    await flushPromises();
    expect(page.text()).toContain("Could not search Accounts");
  });
});
