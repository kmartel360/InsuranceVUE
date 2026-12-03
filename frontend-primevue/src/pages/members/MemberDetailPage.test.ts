import { afterEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import { createPinia } from "pinia";
import PrimeVue from "primevue/config";
import ToastService from "primevue/toastservice";
import ConfirmationService from "primevue/confirmationservice";
import { RouterLinkStub } from "@vue/test-utils";
import MemberDetailPage from "./MemberDetailPage.vue";
import type { MemberDetail, MemberPolicyRole } from "@/services/accountsApi";

const mocks = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock("@/services/membersApi", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/services/membersApi")>();
  return { ...actual, membersApi: { ...actual.membersApi, get: mocks.get } };
});
vi.mock("@/services/googleCalendarApi", () => ({
  googleCalendarApi: {
    getStatus: vi.fn().mockResolvedValue({ data: { data: { connected: false } } }),
  },
}));
vi.mock("vue-router", async (importOriginal) => ({
  ...(await importOriginal<typeof import("vue-router")>()),
  useRoute: () => ({ params: { id: "1" }, fullPath: "/members/1", path: "/members/1" }),
  useRouter: () => ({ push: vi.fn(), back: vi.fn() }),
}));

let wrapper: VueWrapper | undefined;
afterEach(() => {
  wrapper?.unmount();
  vi.clearAllMocks();
});

async function renderRoles(roles: MemberPolicyRole[]) {
  const member: MemberDetail = {
    id: 1,
    version: 1,
    customer_code: "",
    member_type: "insured",
    relationship: null,
    company_name: null,
    first_name: "Jane",
    last_name: "Doe",
    dob: null,
    phones: [],
    emails: [],
    addresses: [],
    is_primary: false,
    notes: null,
    google_contact_id: null,
    created_at: "",
    updated_at: "",
    accounts: [],
    policy_roles: roles,
  };
  mocks.get.mockResolvedValue(member);
  wrapper = mount(MemberDetailPage, {
    global: {
      plugins: [createPinia(), PrimeVue, ToastService, ConfirmationService],
      stubs: {
        RouterLink: RouterLinkStub,
        MemberProfileEditDialog: true,
        GoogleContactSyncDialog: true,
      },
    },
  });
  await flushPromises();
  return wrapper;
}

describe("Member policy roles", () => {
  it("renders a standalone Auto role without linking to retired /auto-policies or a null account", async () => {
    const page = await renderRoles([
      {
        policy_id: null,
        policy_kind: "auto_policy",
        auto_policy_id: 91,
        policy_number: "AUTO-91",
        customer_code: null,
        client_name: null,
        line_of_business: "Auto",
        role_type: "driver",
        role: "driver",
        is_active: false,
        removed_date: null,
      },
    ]);
    const links = page.findAllComponents(RouterLinkStub).map((link) => link.props("to"));
    expect(links).not.toContain("/auto-policies/91");
    expect(links).not.toContain("/accounts/null");
    expect(page.text()).toContain("AUTO-91");
    expect(page.text()).toContain("No linked account");
  });

  it("keeps historical driver removal distinct from policy status", async () => {
    const page = await renderRoles([
      {
        policy_id: 12,
        policy_kind: "policy_rewrite",
        auto_policy_id: null,
        policy_number: "BOUND-12",
        customer_code: "112233",
        client_name: "Jane",
        line_of_business: "Auto",
        role_type: "driver",
        role: "principal",
        is_active: false,
        removed_date: "2026-02-01",
      },
    ]);
    const links = page.findAllComponents(RouterLinkStub).map((link) => link.props("to"));
    expect(links).not.toContain("/auto-policies/91");
    expect(links).toContain("/accounts/112233");
    expect(page.text()).toContain("Removed");
  });
});
