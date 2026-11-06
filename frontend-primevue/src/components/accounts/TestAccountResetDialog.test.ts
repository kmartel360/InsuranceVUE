import { afterEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, shallowMount, type VueWrapper } from "@vue/test-utils";
import { defineComponent } from "vue";
import TestAccountResetDialog from "./TestAccountResetDialog.vue";
import TestAccountCleanupPanel from "./TestAccountCleanupPanel.vue";
import type { TestAccountResetPreview } from "@/services/testAccountResetApi";

const mocks = vi.hoisted(() => ({
  inspect: vi.fn(),
  mark: vi.fn(),
  reset: vi.fn(),
  pending: vi.fn(),
  retry: vi.fn(),
}));
vi.mock("@/services/testAccountResetApi", () => ({ testAccountResetApi: mocks }));

const preview: TestAccountResetPreview = {
  customer_code: "123456",
  account_name: "Fake household",
  version: 3,
  preview_token: "a".repeat(64),
  counts: { account: 1, policy_rewrite_quotes: 2 },
  preserved_member_ids: [45],
  file_count: 2,
  file_bytes: 4096,
};
const stubs = {
  Dialog: defineComponent({
    props: ["visible"],
    template: "<div v-if='visible'><slot /><slot name='footer' /></div>",
  }),
  Button: defineComponent({
    props: ["label", "disabled", "loading"],
    emits: ["click"],
    template:
      "<button :disabled='disabled || loading' @click='$emit(\"click\")'>{{ label }}</button>",
  }),
  InputText: defineComponent({
    props: ["modelValue"],
    emits: ["update:modelValue"],
    template:
      '<input :value="modelValue" @input="$emit(\'update:modelValue\', $event.target.value)" />',
  }),
  Message: defineComponent({ template: "<div><slot /></div>" }),
};

let wrapper: VueWrapper | undefined;
afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
});

async function open(marked = true, enabled = true) {
  mocks.inspect.mockResolvedValue({
    enabled,
    is_test_data: marked,
    version: 3,
    preview: marked && enabled ? preview : null,
  });
  wrapper = shallowMount(TestAccountResetDialog, {
    props: { modelValue: true, customerCode: "123456" },
    global: { stubs },
  });
  await flushPromises();
  return wrapper;
}

function button(component: VueWrapper, label: string) {
  return component.findAll("button").find((item) => item.text() === label)!;
}

it("shows the reviewed scope, files and preserved Members; requires an exact typed code", async () => {
  const component = await open();
  expect(component.text()).toContain("Fake household");
  expect(component.text()).toContain("policy rewrite quotes");
  expect(component.text()).toContain("4,096 bytes");
  expect(component.text()).toContain("45");
  const remove = button(component, "Permanently delete test account");
  expect(remove.element.disabled).toBe(true);
  await component.find("input").setValue("12345");
  expect(remove.element.disabled).toBe(true);
  await component.find("input").setValue("123456");
  expect(remove.element.disabled).toBe(false);
  mocks.reset.mockResolvedValue({ reset_id: "reset-1", cleanup_pending: false });
  await remove.trigger("click");
  await flushPromises();
  expect(mocks.reset).toHaveBeenCalledWith("123456", preview, "123456");
  expect(component.emitted("reset")).toEqual([[{ reset_id: "reset-1", cleanup_pending: false }]]);
});

it("requires a separate marking step and clears confirmation before deletion review", async () => {
  const component = await open(false);
  expect(component.text()).not.toContain("Permanently delete test account");
  await component.find("input").setValue("123456");
  mocks.mark.mockResolvedValue({ is_test_data: true, version: 4 });
  mocks.inspect.mockResolvedValue({
    enabled: true,
    is_test_data: true,
    version: 4,
    preview: { ...preview, version: 4 },
  });
  await button(component, "Mark as fake test data").trigger("click");
  await flushPromises();
  expect(mocks.mark).toHaveBeenCalledWith("123456", 3, "123456", true);
  expect(mocks.reset).not.toHaveBeenCalled();
  expect(component.emitted("marked")).toEqual([[{ is_test_data: true, version: 4 }]]);
  expect(component.find("input").element.value).toBe("");
  expect(button(component, "Permanently delete test account").element.disabled).toBe(true);
});

it("can explicitly remove the test designation without deleting records", async () => {
  const component = await open();
  await component.find("input").setValue("123456");
  mocks.mark.mockResolvedValue({ is_test_data: false, version: 4 });
  mocks.inspect.mockResolvedValue({
    enabled: true,
    is_test_data: false,
    version: 4,
    preview: null,
  });
  await button(component, "Remove test designation").trigger("click");
  await flushPromises();
  expect(mocks.mark).toHaveBeenCalledWith("123456", 3, "123456", false);
  expect(mocks.reset).not.toHaveBeenCalled();
});

it("explains the disabled server switch without offering marking or deletion", async () => {
  const component = await open(false, false);
  expect(component.text()).toContain("testing.account_reset_enabled");
  expect(component.find("input").exists()).toBe(false);
  expect(component.text()).not.toContain("Mark as fake test data");
  expect(mocks.mark).not.toHaveBeenCalled();
  expect(mocks.reset).not.toHaveBeenCalled();
});

it("invalidates confirmation on conflict and never silently reloads or retries deletion", async () => {
  const component = await open();
  await component.find("input").setValue("123456");
  mocks.reset.mockRejectedValue(new Error("Preview changed. Reload and review."));
  await button(component, "Permanently delete test account").trigger("click");
  await flushPromises();
  expect(component.text()).toContain("Preview changed. Reload and review.");
  expect(mocks.reset).toHaveBeenCalledTimes(1);
  expect(mocks.inspect).toHaveBeenCalledTimes(1);
  expect(component.emitted("reset")).toBeUndefined();
  await button(component, "Reload preview").trigger("click");
  await flushPromises();
  expect(component.find("input").element.value).toBe("");
  expect(button(component, "Permanently delete test account").element.disabled).toBe(true);
});

it("reports committed deletion with pending cleanup as a reset result, not a failed deletion", async () => {
  const component = await open();
  await component.find("input").setValue("123456");
  mocks.reset.mockResolvedValue({ reset_id: "receipt-2", cleanup_pending: true });
  await button(component, "Permanently delete test account").trigger("click");
  await flushPromises();
  expect(component.emitted("reset")).toEqual([[{ reset_id: "receipt-2", cleanup_pending: true }]]);
  expect(mocks.reset).toHaveBeenCalledTimes(1);
});

it("disables repeat submission and closing while deletion is in flight", async () => {
  let resolve!: (value: { reset_id: string; cleanup_pending: boolean }) => void;
  mocks.reset.mockReturnValue(
    new Promise((done) => {
      resolve = done;
    }),
  );
  const component = await open();
  await component.find("input").setValue("123456");
  await button(component, "Permanently delete test account").trigger("click");
  expect(button(component, "Cancel").element.disabled).toBe(true);
  expect(button(component, "Reload preview").element.disabled).toBe(true);
  expect(button(component, "Permanently delete test account").element.disabled).toBe(true);
  resolve({ reset_id: "receipt", cleanup_pending: false });
  await flushPromises();
});

it("shows preview refusal and offers an explicit reload without any commands", async () => {
  mocks.inspect.mockRejectedValue(new Error("References outside reset scope: statement_items"));
  wrapper = shallowMount(TestAccountResetDialog, {
    props: { modelValue: true, customerCode: "123456" },
    global: { stubs },
  });
  await flushPromises();
  expect(wrapper.text()).toContain("statement_items");
  expect(wrapper.find("input").exists()).toBe(false);
  expect(mocks.reset).not.toHaveBeenCalled();
});

it("recovers pending file cleanup independently of the deleted account", async () => {
  mocks.pending.mockResolvedValue([
    { reset_id: "receipt", customer_code: "123456", created_at: "2026-01-01" },
  ]);
  wrapper = shallowMount(TestAccountCleanupPanel, { global: { stubs } });
  await flushPromises();
  expect(wrapper.text()).toContain("Account 123456");
  mocks.retry.mockResolvedValueOnce({ reset_id: "receipt", cleanup_pending: true });
  await button(wrapper, "Retry file cleanup").trigger("click");
  await flushPromises();
  expect(wrapper.text()).toContain("File cleanup is still pending");
  expect(wrapper.text()).toContain("Account 123456");
  mocks.retry.mockResolvedValueOnce({ reset_id: "receipt", cleanup_pending: false });
  await button(wrapper, "Retry file cleanup").trigger("click");
  await flushPromises();
  expect(wrapper.text()).toContain("File cleanup completed");
  expect(wrapper.text()).not.toContain("Account 123456");
  expect(mocks.retry).toHaveBeenCalledWith("receipt");
  expect(mocks.reset).not.toHaveBeenCalled();
});

it("reports cleanup-list failures rather than showing an empty success state", async () => {
  mocks.pending.mockRejectedValue(new Error("Cleanup list unavailable"));
  wrapper = shallowMount(TestAccountCleanupPanel, { global: { stubs } });
  await flushPromises();
  expect(wrapper.text()).toContain("Cleanup list unavailable");
  expect(wrapper.text()).not.toContain("No pending test file cleanup");
});
