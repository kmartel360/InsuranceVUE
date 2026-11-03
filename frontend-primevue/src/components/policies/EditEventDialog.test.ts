import { afterEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import InputNumber from "primevue/inputnumber";
import DatePicker from "primevue/datepicker";
import EditEventDialog from "./EditEventDialog.vue";
import type { PolicyEvent } from "@/services/accountsApi";

const mocks = vi.hoisted(() => ({ updateEvent: vi.fn() }));
vi.mock("@/services/policiesApi", () => ({
  policiesApi: { updateEvent: mocks.updateEvent },
}));
let wrapper: VueWrapper | undefined;
afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
  vi.unstubAllGlobals();
});

async function open(overrides: Partial<PolicyEvent> = {}) {
  vi.stubGlobal(
    "matchMedia",
    vi.fn().mockReturnValue({
      matches: false,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }),
  );
  const event: PolicyEvent = {
    id: 12,
    policy_id: 1,
    policy_version: 1,
    policy_number: "TEST-1",
    transaction_type: "PCH",
    transaction_category: "endorsement",
    start_date: "2026-02-01",
    expiry_date: null,
    transaction_date: null,
    premium: null,
    commission_rate: null,
    actual_commission: null,
    statement_month: "2026-02",
    notes: null,
    created_at: null,
    updated_at: null,
    status: "pending",
    ...overrides,
  };
  mocks.updateEvent.mockResolvedValue(event);
  wrapper = mount(EditEventDialog, {
    props: { modelValue: true, event },
    global: { plugins: [PrimeVue], stubs: { teleport: true }, directives: { tooltip: {} } },
  });
  await flushPromises();
  return wrapper;
}

async function save(page: VueWrapper) {
  await page
    .findAllComponents(Button)
    .find((item) => item.props("label") === "Save Changes")!
    .trigger("click");
  await flushPromises();
}

describe("Transaction confirmation inputs", () => {
  it("preserves blank premium as unknown rather than inventing zero", async () => {
    const page = await open();
    expect(page.text()).toContain("Leave unknown premium blank");
    await save(page);
    expect(mocks.updateEvent).toHaveBeenCalledWith(
      12,
      expect.objectContaining({
        premium: null,
        statement_month: "2026-02",
      }),
    );
  });

  it("sends an explicit zero for confirmation", async () => {
    const page = await open();
    page.findComponent(InputNumber).vm.$emit("update:modelValue", 0);
    await flushPromises();
    await save(page);
    expect(mocks.updateEvent).toHaveBeenCalledWith(12, expect.objectContaining({ premium: 0 }));
    expect(page.emitted("success")).toHaveLength(1);
  });

  it("allows unknown pending statement month to remain null", async () => {
    const page = await open({ statement_month: null });
    await save(page);
    expect(mocks.updateEvent).toHaveBeenCalledWith(
      12,
      expect.objectContaining({
        premium: null,
        statement_month: null,
      }),
    );
  });

  it.each(["premium", "statement_month"])(
    "rejects clearing confirmed %s before submitting",
    async (field) => {
      const page = await open({ status: "confirmed", premium: "0" });
      if (field === "premium") {
        page.findComponent(InputNumber).vm.$emit("update:modelValue", null);
      } else {
        page.findComponent(DatePicker).vm.$emit("update:modelValue", null);
      }
      await flushPromises();
      await save(page);
      expect(mocks.updateEvent).not.toHaveBeenCalled();
      expect(page.emitted("error")?.[0]?.[0]).toContain("cannot be cleared");
    },
  );

  it("shows failed confirmation without reporting success", async () => {
    const page = await open();
    mocks.updateEvent.mockRejectedValue({
      response: { data: { error: "Commission calculation failed" } },
    });
    await save(page);
    expect(page.emitted("error")?.[0]?.[0]).toContain("Commission calculation failed");
    expect(page.emitted("success")).toBeUndefined();
  });
});
