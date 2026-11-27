import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import PrimeVue from "primevue/config";
import ToastService from "primevue/toastservice";
import Button from "primevue/button";
import Select from "primevue/select";
import ClientFormDialog from "./ClientFormDialog.vue";
import { useAuthStore } from "@/stores/auth";

const mocks = vi.hoisted(() => ({ list: vi.fn(), create: vi.fn() }));
vi.mock("@/services/organizationsApi", () => ({ branchesApi: { list: mocks.list } }));
vi.mock("@/services/accountsApi", () => ({
  accountsApi: {
    create: mocks.create,
    generateCode: vi.fn().mockResolvedValue("112233"),
  },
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
  wrapper = undefined;
  vi.clearAllMocks();
  vi.unstubAllGlobals();
});

async function openForm(branch: number | null) {
  const pinia = createPinia();
  setActivePinia(pinia);
  useAuthStore().user = {
    id: 7,
    email: "agent@example.test",
    username: "agent",
    is_admin: true,
    brokerage_id: null,
    branch_id: branch,
    roles: [],
  };
  wrapper = mount(ClientFormDialog, {
    attachTo: document.body,
    props: { modelValue: false },
    global: {
      plugins: [pinia, PrimeVue, ToastService],
      stubs: { AddressAutocomplete: true, teleport: true },
      directives: { tooltip: () => {} },
    },
  });
  await wrapper.setProps({ modelValue: true });
  await flushPromises();
  return wrapper;
}

function clickButton(page: VueWrapper, label: string) {
  const button = page.findAllComponents(Button).find((item) => item.props("label") === label);
  expect(button).toBeDefined();
  return button!.trigger("click");
}

async function reachAccountStep(page: VueWrapper) {
  await page
    .findAll("p")
    .find((item) => item.text() === "commercial")!
    .trigger("click");
  await clickButton(page, "Next");
  await page.get('input[placeholder="ABC Corp Ltd."]').setValue("Synthetic Company");
  await clickButton(page, "Next");
  await flushPromises();
}

describe("Account owning branch", () => {
  it("loads branch choices for a user without a default and surfaces load errors", async () => {
    mocks.list.mockRejectedValueOnce(new Error("offline"));
    const page = await openForm(null);
    expect(mocks.list).toHaveBeenCalledWith({ is_active: true });
    await reachAccountStep(page);
    expect(document.body.textContent).toContain("Could not load branches");
    expect(page.findComponent(Select).exists()).toBe(true);
  });

  it("does not fetch branch choices when a profile already has a default", async () => {
    await openForm(3);
    expect(mocks.list).not.toHaveBeenCalled();
  });

  it("requires a branch and submits its identifier with account creation", async () => {
    mocks.list.mockResolvedValue({ branches: [{ id: 8, name: "Main branch" }] });
    mocks.create.mockResolvedValue({ customer_code: "112233", name: "Synthetic Company", version: 1 });
    const page = await openForm(null);
    await reachAccountStep(page);
    await clickButton(page, "Create Account");
    expect(mocks.create).not.toHaveBeenCalled();
    expect(page.text()).toContain("Select an owning branch");
    page.findComponent(Select).vm.$emit("update:modelValue", 8);
    await flushPromises();
    await clickButton(page, "Create Account");
    await flushPromises();
    expect(mocks.create).toHaveBeenCalledWith(
      expect.objectContaining({ branch_id: 8, members: [expect.objectContaining({ member_type: "entity" })] }),
    );
    expect(page.emitted("saved")).toHaveLength(1);
  });

  it("omits blank optional member contact rows when creating a commercial account", async () => {
    mocks.create.mockResolvedValue({
      customer_code: "112233",
      name: "Synthetic Company",
      version: 1,
    });
    const page = await openForm(3);

    await page.findAll("p").find((item) => item.text() === "commercial")!.trigger("click");
    await clickButton(page, "Next");
    await page.get('input[placeholder="ABC Corp Ltd."]').setValue("Synthetic Company");
    await clickButton(page, "Add phone");
    await clickButton(page, "Add email");
    await clickButton(page, "Next");
    await flushPromises();
    await clickButton(page, "Create Account");
    await flushPromises();

    expect(mocks.create).toHaveBeenCalledWith(
      expect.objectContaining({
        members: [expect.objectContaining({ phones: [], emails: [] })],
      }),
    );
    expect(page.emitted("saved")).toHaveLength(1);
  });
});
