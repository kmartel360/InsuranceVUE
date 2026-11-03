import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import ToastService from "primevue/toastservice";
import Button from "primevue/button";
import RadioButton from "primevue/radiobutton";
import MergeMemberDialog from "./MergeMemberDialog.vue";
import type { MergeCandidate, MergePreview } from "@/services/membersApi";

const mocks = vi.hoisted(() => ({ preview: vi.fn(), merge: vi.fn() }));
vi.mock("@/services/membersApi", () => ({
  membersApi: { mergePreview: mocks.preview, merge: mocks.merge },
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

const memberA: MergeCandidate = {
  id: 1,
  member_type: "insured",
  first_name: "Survivor",
  last_name: "Person",
  company_name: null,
  accounts: [],
};
const memberB: MergeCandidate = { ...memberA, id: 2, first_name: "Duplicate" };

function previewData(): MergePreview {
  return {
    survivor: {
      ...memberA,
      version: 1,
      customer_code: "",
      relationship: null,
      dob: null,
      phones: [],
      emails: [],
      addresses: [],
      is_primary: false,
      notes: null,
      google_contact_id: null,
      created_at: "",
      updated_at: "",
    },
    duplicate: {
      ...memberB,
      version: 1,
      customer_code: "",
      relationship: null,
      dob: null,
      phones: [],
      emails: [],
      addresses: [],
      is_primary: false,
      notes: null,
      google_contact_id: null,
      created_at: "",
      updated_at: "",
    },
    field_diffs: [],
    duplicate_accounts: [],
    overlapping_account_codes: [],
    duplicate_policy_insured_count: 0,
    duplicate_policy_driver_count: 0,
    role_collisions: [],
    duplicate_has_google_contact: false,
    survivor_has_google_contact: false,
    duplicate_has_auto_profile: false,
    survivor_has_auto_profile: false,
    preview_token: "a".repeat(64),
    contact_merge: [
      {
        field: "addresses",
        entries: [
          { type: "home", is_primary: true, address1: "1 First Street" },
          { type: "mailing", is_primary: true, address1: "2 Second Street" },
        ],
        primary_indices: [0, 1],
        requires_primary_choice: true,
      },
    ],
  };
}

async function openDialog() {
  wrapper = mount(MergeMemberDialog, {
    props: { visible: false, memberA, memberB },
    global: { plugins: [PrimeVue, ToastService], stubs: { teleport: true } },
  });
  await wrapper.setProps({ visible: true });
  await flushPromises();
  return wrapper;
}

function button(page: VueWrapper, label: string) {
  return page.findAllComponents(Button).find((item) => item.props("label") === label)!;
}

describe("Member merge confirmation", () => {
  it("ignores an older preview after the survivor selection changes", async () => {
    let resolveFirst!: (value: MergePreview) => void;
    const first = new Promise<MergePreview>((resolve) => {
      resolveFirst = resolve;
    });
    const second = { ...previewData(), contact_merge: [], preview_token: "b".repeat(64) };
    mocks.preview.mockReturnValueOnce(first).mockResolvedValueOnce(second);
    mocks.merge.mockResolvedValue({});
    const page = await openDialog();
    await page
      .findAll("button")
      .find((item) => item.text().includes("Duplicate Person"))!
      .trigger("click");
    await flushPromises();
    resolveFirst(previewData());
    await flushPromises();
    expect(page.text()).not.toContain("1 First Street");
    await button(page, "Merge").trigger("click");
    await flushPromises();
    expect(mocks.merge).toHaveBeenCalledWith(2, 1, {}, {}, "b".repeat(64), 1, 1);
  });

  it("requires a primary choice, shows both retained values, and submits the preview fingerprint", async () => {
    mocks.preview.mockResolvedValue(previewData());
    mocks.merge.mockResolvedValue({});
    const page = await openDialog();
    expect(page.text()).toContain("1 First Street");
    expect(page.text()).toContain("2 Second Street");
    expect(button(page, "Merge").attributes("disabled")).toBeDefined();
    page
      .findAllComponents(RadioButton)
      .find((item) => item.props("inputId") === "primary-addresses-1")!
      .vm.$emit("update:modelValue", 1);
    await flushPromises();
    expect(button(page, "Merge").attributes("disabled")).toBeUndefined();
    await button(page, "Merge").trigger("click");
    await flushPromises();
    expect(mocks.merge).toHaveBeenCalledWith(1, 2, {}, { addresses: 1 }, "a".repeat(64), 1, 1);
    expect(page.emitted("merged")).toEqual([[1]]);
  });

  it("shows a retry action when preview loading fails", async () => {
    mocks.preview.mockRejectedValueOnce(new Error("offline")).mockResolvedValue(previewData());
    const page = await openDialog();
    expect(page.text()).toContain("No changes were made");
    expect(button(page, "Merge").attributes("disabled")).toBeDefined();
    await button(page, "Reload preview").trigger("click");
    await flushPromises();
    expect(page.text()).toContain("2 Second Street");
  });

  it("reloads a rejected merge preview and requires a fresh primary choice", async () => {
    mocks.preview.mockResolvedValue(previewData());
    mocks.merge.mockRejectedValue({ response: { data: { message: "Merge data changed" } } });
    const page = await openDialog();
    page.findAllComponents(RadioButton)[0]!.vm.$emit("update:modelValue", 0);
    await flushPromises();
    await button(page, "Merge").trigger("click");
    await flushPromises();
    expect(mocks.preview).toHaveBeenCalledTimes(2);
    expect(button(page, "Merge").attributes("disabled")).toBeDefined();
    expect(page.emitted("merged")).toBeUndefined();
  });
});
