import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, RouterLinkStub, type VueWrapper } from "@vue/test-utils";
import { createPinia } from "pinia";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import ToggleSwitch from "primevue/toggleswitch";
import { AxiosError } from "axios";
import ProspectsPage from "./ProspectsPage.vue";
import XDatesTab from "@/components/prospects/XDatesTab.vue";
import ProspectEmailDialog from "@/components/prospects/ProspectEmailDialog.vue";
import type { Prospect, XDateRecord } from "@/services/prospectsApi";

const mocks = vi.hoisted(() => ({
  list: vi.fn(),
  listXDates: vi.fn(),
  logEmail: vi.fn(),
  templates: vi.fn(),
  mail: vi.fn(),
  toast: vi.fn(),
  push: vi.fn(),
}));
vi.mock("@/services/prospectsApi", () => ({
  prospectsApi: { list: mocks.list, listXDates: mocks.listXDates, logEmail: mocks.logEmail },
}));
vi.mock("@/services/emailTemplatesApi", () => ({
  emailTemplatesApi: { getAll: mocks.templates },
}));
vi.mock("@/utils/emailDelivery", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/utils/emailDelivery")>()),
  openMailto: mocks.mail,
}));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toast }) }));
vi.mock("primevue/useconfirm", () => ({ useConfirm: () => ({ require: vi.fn() }) }));
vi.mock("@/components/accounts/ClientFormDialog.vue", () => ({ default: { template: "<div />" } }));
vi.mock("vue-router", async (importOriginal) => ({
  ...(await importOriginal<typeof import("vue-router")>()),
  useRouter: () => ({ push: mocks.push }),
  useRoute: () => ({ query: {}, fullPath: "/prospects" }),
}));

const record: XDateRecord = {
  id: 8,
  version: 3,
  client_customer_code: "123456",
  status: "quote",
  policy_number: "BINDER-8",
  line_of_business_name: "Auto",
  insurance_company_name: "Example Insurer",
  contract_type: "auto",
  coverage_type: "auto",
  start_date: "2028-02-29",
  expiry_date: "2029-02-28",
  premium: 1200,
  days_remaining: 30,
  overdue: false,
  prospect: {
    id: "123456",
    version: 5,
    display_name: "Example Prospect",
    status: "quoted",
    do_not_solicit: false,
    emails: [{ type: "primary", email: "prospect@example.test" }],
    phones: [],
  },
};

const prospect: Prospect = {
  ...record.prospect,
  customer_code: "123456",
  customer_type: "personal",
  brokerage_id: 1,
  branch_id: 2,
  assigned_user_id: 3,
  assigned_user_name: "Assigned Broker",
  first_name: null,
  last_name: null,
  company_name: null,
  address: null,
  city: null,
  province: null,
  postal_code: null,
  source: null,
  status: "quoted",
  lifecycle_status: "quoted",
  is_prospect: true,
  lines_of_business_interest: ["Auto"],
  estimated_annual_premium: null,
  notes: null,
  follow_up_date: null,
  created_at: "2026-11-18",
  updated_at: "2026-11-18",
  quotes: [record],
};
const global = {
  plugins: [createPinia(), PrimeVue],
  directives: { tooltip: () => {} },
  stubs: { teleport: true, RouterLink: RouterLinkStub },
};
let wrapper: VueWrapper | undefined;

class ResizeObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}

beforeEach(() => {
  vi.resetAllMocks();
  vi.stubGlobal("ResizeObserver", ResizeObserverStub);
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  mocks.list.mockResolvedValue({ success: true, data: [structuredClone(prospect)] });
  mocks.listXDates.mockResolvedValue([structuredClone(record)]);
  mocks.templates.mockResolvedValue({ data: { data: [] } });
  mocks.mail.mockResolvedValue(undefined);
  mocks.logEmail.mockResolvedValue({
    notes: "Mail app opened",
    version: 6,
    follow_up_date: "2029-02-28",
  });
});
afterEach(() => {
  wrapper?.unmount();
  wrapper = undefined;
  vi.unstubAllGlobals();
});

function propsOf<T>(component: { props(): object }): T {
  return component.props() as T;
}

async function openEmail() {
  wrapper = mount(ProspectEmailDialog, {
    props: { modelValue: true, record: structuredClone(record) },
    global,
  });
  await flushPromises();
  return wrapper;
}

async function send() {
  const button = wrapper!
    .findAllComponents(Button)
    .find((item) => ["Open in Mail App", "Save follow-up"].includes(item.props("label") ?? ""));
  expect(button).toBeDefined();
  await button!.trigger("click");
  await flushPromises();
}

it("links prospect quotes to the appropriate rewrite editor without legacy policy routes", async () => {
  wrapper = mount(ProspectsPage, {
    global: { ...global, stubs: { ...global.stubs, XDatesTab: true } },
  });
  await flushPromises();
  const links = wrapper
    .findAllComponents(RouterLinkStub)
    .map((link) => propsOf<{ to: unknown }>(link).to);
  expect(links).toContainEqual({
    name: "policy-rewrite-auto-quote-edit",
    params: { customerCode: "123456", quoteId: 8 },
    query: { returnTo: "/prospects" },
  });
  expect(wrapper.text()).toContain("Auto");
});

it("opens form-backed X-dates in rewrite and supplies the selected versions to email", async () => {
  mocks.listXDates.mockResolvedValue([
    { ...record, contract_type: "form", line_of_business_name: "Commercial Form" },
  ]);
  wrapper = mount(XDatesTab, {
    global: { ...global, stubs: { ...global.stubs, ProspectEmailDialog: true } },
  });
  await flushPromises();
  const links = wrapper
    .findAllComponents(RouterLinkStub)
    .map((link) => propsOf<{ to: unknown }>(link).to);
  expect(links).toContainEqual({
    name: "policy-rewrite-form-quote-edit",
    params: { customerCode: "123456", quoteId: 8 },
    query: { returnTo: "/prospects?tab=x-dates" },
  });
  const emailButton = wrapper
    .findAllComponents(Button)
    .find((button) => button.props("icon") === "pi pi-envelope");
  await emailButton!.trigger("click");
  const email = wrapper.findComponent({ name: "ProspectEmailDialog" });
  expect(propsOf<{ record: XDateRecord }>(email).record.prospect.version).toBe(5);
  email.vm.$emit("sent");
  await flushPromises();
  expect(wrapper.emitted("updated")).toHaveLength(1);
});

it("prefills the first email opening and schedules follow-up without legacy re-dating", async () => {
  await openEmail();
  expect(wrapper!.find("input").element.value).toBe("prospect@example.test");
  expect(wrapper!.text()).toContain("2029-02-28");
  expect(wrapper!.text()).toContain("Quote dates and saved reviews stay unchanged.");
  await send();
  expect(mocks.mail).toHaveBeenCalledOnce();
  expect(mocks.logEmail).toHaveBeenCalledWith("123456", {
    subject: "Your AUTO renewal — 2028-02-29",
    version: 5,
    quoteId: 8,
    quoteVersion: 3,
    scheduleFollowUp: true,
  });
  expect(wrapper!.emitted("sent")).toHaveLength(1);
});

it("lets staff log email without replacing an existing follow-up", async () => {
  await openEmail();
  wrapper!.findComponent(ToggleSwitch).vm.$emit("update:modelValue", false);
  await send();
  expect(mocks.logEmail).toHaveBeenCalledWith(
    "123456",
    expect.objectContaining({ scheduleFollowUp: false }),
  );
});

it("stops stale follow-up retries and tells staff that the mail already opened", async () => {
  mocks.logEmail.mockRejectedValue(
    Object.assign(new AxiosError("Conflict"), {
      response: { status: 409, data: { message: "Version conflict." } },
    }),
  );
  await openEmail();
  await send();
  expect(mocks.toast).toHaveBeenCalledWith(
    expect.objectContaining({
      summary: "Mail opened; follow-up not saved",
      detail: expect.stringContaining("reload X-Dates"),
    }),
  );
  await send();
  expect(mocks.logEmail).toHaveBeenCalledOnce();
  expect(wrapper!.emitted("sent")).toBeUndefined();
});

it("retries a failed note save without opening a second mail window", async () => {
  mocks.logEmail.mockRejectedValueOnce(new Error("Service unavailable"));
  await openEmail();
  await send();
  await send();
  expect(mocks.mail).toHaveBeenCalledOnce();
  expect(mocks.logEmail).toHaveBeenCalledTimes(2);
  expect(wrapper!.emitted("sent")).toHaveLength(1);
});
