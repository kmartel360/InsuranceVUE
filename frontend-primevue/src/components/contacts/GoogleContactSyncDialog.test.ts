import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import GoogleContactSyncDialog from "./GoogleContactSyncDialog.vue";
import type { GoogleContact } from "@/services/googleContactsApi";

const mocks = vi.hoisted(() => ({
  account: vi.fn(),
  members: vi.fn(),
  member: vi.fn(),
  syncUpdate: vi.fn(),
  toast: vi.fn(),
}));
vi.mock("@/services/accountsApi", () => ({
  accountsApi: { get: mocks.account },
}));
vi.mock("@/services/membersApi", () => ({
  membersApi: { listForAccount: mocks.members, get: mocks.member },
}));
vi.mock("@/services/googleContactsApi", () => ({
  googleContactsApi: { syncUpdate: mocks.syncUpdate },
}));
vi.mock("primevue/usetoast", () => ({
  useToast: () => ({ add: mocks.toast }),
}));

const contact: GoogleContact = {
  id: 48,
  google_resource_name: "people/48",
  display_name: "Test Person",
  given_name: "Test",
  family_name: "Person",
  organization: null,
  photo_url: null,
  emails: [],
  phone_numbers: [],
  google_address1: null,
  google_city: null,
  google_province: null,
  google_postal_code: null,
  google_dob: null,
  synced_at: null,
  match_status: "approved",
  match_score: null,
  matched_client_id: "123456",
  matched_client_name: "Test Person",
  matched_member_id: 7,
  best_candidate_id: null,
  best_candidate_name: null,
  matched_insurance_company_id: null,
  matched_insurance_company_name: null,
};
const member = {
  id: 7,
  version: 5,
  first_name: "Test",
  last_name: "Person",
  member_type: "insured",
  is_primary: true,
  emails: [],
  phones: [],
  addresses: [],
};
let wrapper: VueWrapper | undefined;

beforeEach(() => {
  mocks.account.mockResolvedValue({
    customer_code: "123456",
    customer_type: "personal",
    name: "Test Person",
    version: 11,
    emails: [],
    phones: [],
  });
  mocks.members.mockResolvedValue([member]);
  mocks.member.mockResolvedValue(member);
  mocks.syncUpdate.mockResolvedValue({
    data: { data: { app_updated: true, google_updated: true, contact } },
  });
});
afterEach(() => {
  wrapper?.unmount();
  wrapper = undefined;
  vi.resetAllMocks();
});

async function openDialog(selectedContact = contact) {
  wrapper = mount(GoogleContactSyncDialog, {
    props: { modelValue: false, contact: selectedContact },
    global: {
      plugins: [PrimeVue],
      directives: { tooltip: () => {} },
      stubs: {
        Dialog: { template: "<div><slot /><slot name='footer' /></div>" },
      },
    },
  });
  await wrapper.setProps({ modelValue: true });
  await flushPromises();
  return wrapper;
}

function button(page: VueWrapper, label: string) {
  return page.findAllComponents(Button).find((item) => item.props("label") === label)!;
}

describe("Google contact sync version contract", () => {
  it.each(["Update App Only", "Sync Both"])(
    "sends the loaded Member version for %s",
    async (label) => {
      const page = await openDialog();
      await button(page, label).trigger("click");
      await flushPromises();
      expect(mocks.syncUpdate).toHaveBeenCalledWith(
        48,
        expect.objectContaining({
          update_app: true,
          update_google: label === "Sync Both",
          app: expect.objectContaining({ member_version: 5 }),
        }),
      );
      expect(page.emitted("synced")).toEqual([[contact]]);
    },
  );

  it("uses the Account version for a legacy link without a source Member", async () => {
    mocks.members.mockResolvedValue([]);
    const page = await openDialog({ ...contact, matched_member_id: null });
    await button(page, "Update App Only").trigger("click");
    await flushPromises();
    expect(mocks.syncUpdate).toHaveBeenCalledWith(
      48,
      expect.objectContaining({ app: expect.objectContaining({ account_version: 11 }) }),
    );
  });

  it("loads the explicitly linked Member even when not in the active Account list", async () => {
    mocks.members.mockResolvedValue([]);
    const page = await openDialog();
    await button(page, "Sync Both").trigger("click");
    await flushPromises();
    expect(mocks.member).toHaveBeenCalledWith(7);
    expect(mocks.syncUpdate).toHaveBeenCalledWith(
      48,
      expect.objectContaining({ app: expect.objectContaining({ member_version: 5 }) }),
    );
  });

  it("does not mistake a non-primary insured for the backend's legacy source Member", async () => {
    mocks.members.mockResolvedValue([{ ...member, is_primary: false }]);
    const page = await openDialog({ ...contact, matched_member_id: null });
    await button(page, "Update App Only").trigger("click");
    await flushPromises();
    expect(mocks.syncUpdate).toHaveBeenCalledWith(
      48,
      expect.objectContaining({ app: expect.objectContaining({ account_version: 11 }) }),
    );
  });

  it("uses the primary insured version for a legacy personal link", async () => {
    const page = await openDialog({ ...contact, matched_member_id: null });
    await button(page, "Update App Only").trigger("click");
    await flushPromises();
    expect(mocks.syncUpdate).toHaveBeenCalledWith(
      48,
      expect.objectContaining({ app: expect.objectContaining({ member_version: 5 }) }),
    );
  });

  it("uses the oldest entity version for a legacy commercial link without a primary entity", async () => {
    mocks.account.mockResolvedValue({
      customer_code: "123456",
      customer_type: "commercial",
      name: "Test Inc",
      version: 11,
    });
    mocks.members.mockResolvedValue([
      { ...member, id: 9, member_type: "contact", is_primary: true },
      { ...member, id: 8, version: 6, member_type: "entity", is_primary: false },
      { ...member, member_type: "entity", is_primary: false },
    ]);
    const page = await openDialog({ ...contact, matched_member_id: null });
    await button(page, "Update App Only").trigger("click");
    await flushPromises();
    expect(mocks.syncUpdate).toHaveBeenCalledWith(
      48,
      expect.objectContaining({ app: expect.objectContaining({ member_version: 5 }) }),
    );
  });

  it("disables saving when loading the linked profile fails", async () => {
    mocks.members.mockResolvedValue([]);
    mocks.member.mockRejectedValue(new Error("Member unavailable"));
    const page = await openDialog();
    for (const label of ["Update App Only", "Update Google Only", "Sync Both"]) {
      expect(button(page, label).attributes("disabled")).toBeDefined();
    }
    expect(mocks.syncUpdate).not.toHaveBeenCalled();
    expect(mocks.toast).toHaveBeenCalledWith(
      expect.objectContaining({ severity: "error", detail: "Failed to load client data" }),
    );
  });

  it("keeps Google-only updates independent of app version validation", async () => {
    mocks.members.mockResolvedValue([{ ...member, version: undefined }]);
    const page = await openDialog();
    await button(page, "Update Google Only").trigger("click");
    await flushPromises();
    expect(mocks.syncUpdate).toHaveBeenCalledWith(
      48,
      expect.objectContaining({ update_app: false, update_google: true }),
    );
  });

  it("does not submit an app update without a loaded version", async () => {
    mocks.members.mockResolvedValue([{ ...member, version: undefined }]);
    const page = await openDialog();
    await button(page, "Sync Both").trigger("click");
    await flushPromises();
    expect(mocks.syncUpdate).not.toHaveBeenCalled();
    expect(mocks.toast).toHaveBeenCalledWith(
      expect.objectContaining({ severity: "error", detail: expect.stringContaining("version") }),
    );
    expect(page.emitted("update:modelValue")).toBeUndefined();
  });

  it("preserves input and does not retry when the loaded version is stale", async () => {
    mocks.syncUpdate.mockRejectedValue({
      response: {
        status: 409,
        data: { message: "The record changed. Reload and review before retrying." },
      },
    });
    const page = await openDialog();
    await button(page, "Sync Both").trigger("click");
    await flushPromises();
    expect(mocks.syncUpdate).toHaveBeenCalledTimes(1);
    expect(mocks.members).toHaveBeenCalledTimes(1);
    expect(page.emitted("synced")).toBeUndefined();
    expect(page.emitted("update:modelValue")).toBeUndefined();
    expect(mocks.toast).toHaveBeenCalledWith(
      expect.objectContaining({
        severity: "error",
        detail: expect.stringContaining("Reload and review"),
      }),
    );
  });
});
