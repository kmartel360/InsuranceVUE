import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import DatePicker from "primevue/datepicker";
import Select from "primevue/select";
import Textarea from "primevue/textarea";
import ToggleSwitch from "primevue/toggleswitch";
import ClientEditDrawer from "./ClientEditDrawer.vue";
import type { Client } from "@/services/clientsApi";

const mocks = vi.hoisted(() => ({
  convert: vi.fn(),
  update: vi.fn(),
  toast: vi.fn(),
  brokerages: vi.fn(),
  branches: vi.fn(),
  users: vi.fn(),
}));

vi.mock("@/services/clientsApi", () => ({
  clientsApi: { update: mocks.update },
}));
vi.mock("@/services/prospectsApi", () => ({
  prospectsApi: { convert: mocks.convert },
}));
vi.mock("@/services/organizationsApi", () => ({
  brokeragesApi: { list: mocks.brokerages },
  branchesApi: { list: mocks.branches },
}));
vi.mock("@/services/userManagementApi", () => ({
  default: { getUsers: mocks.users },
}));
vi.mock("primevue/usetoast", () => ({
  useToast: () => ({ add: mocks.toast }),
}));

let wrapper: VueWrapper | undefined;

const prospect: Client = {
  customer_code: "123456",
  customer_type: "personal",
  name: "Test Prospect",
  contact: null,
  phones: [],
  emails: [],
  primary_phone: null,
  primary_email: null,
  address1: null,
  address2: null,
  city: null,
  province: null,
  postal_code: null,
  notes: "Keep these notes",
  active: true,
  brokerage_id: null,
  branch_id: null,
  writing_user_id: null,
  is_prospect: true,
  lifecycle_status: "new",
  source: null,
  prospect_stage: null,
  do_not_solicit: false,
  follow_up_date: null,
  estimated_annual_premium: null,
  created_at: null,
  updated_at: null,
  version: 7,
  total_premium: null,
  total_premium_formatted: null,
  total_commission: null,
  total_commission_formatted: null,
};

beforeEach(() => {
  vi.stubGlobal(
    "matchMedia",
    vi.fn().mockReturnValue({
      matches: false,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }),
  );
});

afterEach(() => {
  wrapper?.unmount();
  wrapper = undefined;
  vi.resetAllMocks();
  vi.unstubAllGlobals();
});

describe("ClientEditDrawer concurrency versions", () => {
  it("uses the returned Account version after converting a prospect", async () => {
    mocks.convert.mockResolvedValue({ customer_code: prospect.customer_code, version: 8 });
    mocks.update.mockResolvedValue({ ...prospect, is_prospect: false, version: 9 });
    mocks.brokerages.mockResolvedValue({ brokerages: [] });
    mocks.branches.mockResolvedValue({ branches: [] });
    mocks.users.mockResolvedValue({ data: [] });

    wrapper = mount(ClientEditDrawer, {
      props: { modelValue: true, client: prospect },
      global: {
        plugins: [PrimeVue],
        components: { Button, DatePicker, Select, Textarea, ToggleSwitch },
        stubs: { teleport: true },
      },
    });
    await flushPromises();

    wrapper
      .findAllComponents(ToggleSwitch)
      .find((toggle) => toggle.props("inputId") === "drawer-client-prospect")!
      .vm.$emit("update:modelValue", false);
    await flushPromises();

    await wrapper
      .findAllComponents(Button)
      .find((button) => button.props("label") === "Save Changes")!
      .trigger("click");
    await flushPromises();

    expect(mocks.convert).toHaveBeenCalledWith(prospect.customer_code, prospect.version);
    expect(mocks.update).toHaveBeenCalledWith(
      prospect.customer_code,
      expect.objectContaining({ version: 8 }),
    );
    expect(mocks.update).toHaveBeenCalledTimes(1);
    expect(wrapper.emitted("saved")).toHaveLength(1);
  });

  it("preserves unsaved form values and does not retry after a version conflict", async () => {
    mocks.update.mockRejectedValue({
      response: { data: { error: "Version conflict" } },
    });
    mocks.brokerages.mockResolvedValue({ brokerages: [] });
    mocks.branches.mockResolvedValue({ branches: [] });
    mocks.users.mockResolvedValue({ data: [] });

    wrapper = mount(ClientEditDrawer, {
      props: { modelValue: true, client: { ...prospect, is_prospect: false } },
      global: {
        plugins: [PrimeVue],
        components: { Button, DatePicker, Select, Textarea, ToggleSwitch },
        stubs: { teleport: true },
      },
    });
    await flushPromises();
    const notes = wrapper.findComponent(Textarea);
    await notes.setValue("Unsaved review notes");

    await wrapper
      .findAllComponents(Button)
      .find((button) => button.props("label") === "Save Changes")!
      .trigger("click");
    await flushPromises();

    expect(mocks.update).toHaveBeenCalledTimes(1);
    expect(mocks.update).toHaveBeenCalledWith(
      prospect.customer_code,
      expect.objectContaining({ notes: "Unsaved review notes", version: prospect.version }),
    );
    expect(notes.props("modelValue")).toBe("Unsaved review notes");
    expect(wrapper.emitted("saved")).toBeUndefined();
    expect(mocks.toast).toHaveBeenCalledWith(
      expect.objectContaining({ severity: "error", detail: "Failed to save changes" }),
    );
  });
});
