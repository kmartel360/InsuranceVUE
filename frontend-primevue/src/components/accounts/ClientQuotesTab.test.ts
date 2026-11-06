import { afterEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, shallowMount, type VueWrapper } from "@vue/test-utils";
import { defineComponent } from "vue";
import ClientQuotesTab from "./ClientQuotesTab.vue";
import RewriteAutoIssueDialog from "@/modules/policy-rewrite/components/RewriteAutoIssueDialog.vue";

const mocks = vi.hoisted(() => ({
  delete: vi.fn(),
  toast: vi.fn(),
  push: vi.fn(),
  listRewrite: vi.fn(),
  review: vi.fn(),
  issue: vi.fn(),
}));
vi.mock("@/services/policiesApi", () => ({ policiesApi: { delete: mocks.delete } }));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toast }) }));
vi.mock("vue-router", () => ({
  useRouter: () => ({
    push: mocks.push,
    currentRoute: { value: { fullPath: "/accounts/123456?tab=quotes" } },
  }),
}));
vi.mock("@/stores/tabs", () => ({ useTabStore: () => ({}) }));
vi.mock("@/services/policyRewriteApi", () => ({
  policyRewriteApi: {
    listAutoQuotes: mocks.listRewrite,
    reviewAutoQuote: mocks.review,
    issueAutoQuote: mocks.issue,
  },
}));

let wrapper: VueWrapper | undefined;
afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
});

async function openDelete(version: number | undefined = 2) {
  mocks.listRewrite.mockResolvedValue([]);
  wrapper = shallowMount(ClientQuotesTab, {
    props: { quotes: [], customerCode: "123456" },
    global: {
      stubs: {
        Dialog: defineComponent({
          props: ["visible"],
          template: "<div v-if='visible'><slot /><slot name='footer' /></div>",
        }),
        Button: defineComponent({
          props: ["label"],
          emits: ["click"],
          template: "<button @click='$emit(\"click\")'>{{ label }}</button>",
        }),
        DataTable: true,
        Column: true,
      },
    },
  });
  // Script-setup bindings are exposed to the render context, not the public instance.
  const vm = wrapper.vm as typeof wrapper.vm & {
    onOpenDeleteConfirm: (quote: { id: number; policy_number: string; version?: number }) => void;
  };
  vm.onOpenDeleteConfirm({
    id: 643,
    policy_number: "QUOTE-643",
    ...(version == null ? {} : { version }),
  });
  await flushPromises();
  return wrapper;
}

it("deletes with the loaded version and reloads only after success", async () => {
  mocks.delete.mockResolvedValue(undefined);
  const component = await openDelete();
  await component
    .findAll("button")
    .find((button) => button.text() === "Delete")!
    .trigger("click");
  await flushPromises();
  expect(mocks.delete).toHaveBeenCalledWith(643, 2);
  expect(component.emitted("reload")).toHaveLength(1);
  expect(component.text()).not.toContain("This cannot be undone.");
});

it("retains confirmation on a conflict without fetching a new version or retrying", async () => {
  mocks.delete.mockRejectedValue({
    response: { status: 409, data: { message: "Reload and review before retrying." } },
  });
  const component = await openDelete();
  await component
    .findAll("button")
    .find((button) => button.text() === "Delete")!
    .trigger("click");
  await flushPromises();
  expect(mocks.delete).toHaveBeenCalledTimes(1);
  expect(component.emitted("reload")).toBeUndefined();
  expect(component.text()).toContain("This cannot be undone.");
  expect(mocks.toast).toHaveBeenCalledWith(
    expect.objectContaining({
      severity: "error",
      detail: "Reload and review before retrying.",
    }),
  );
});

it("reports an invalid loaded version without submitting a deletion", async () => {
  const component = await openDelete(0);
  await component
    .findAll("button")
    .find((button) => button.text() === "Delete")!
    .trigger("click");
  await flushPromises();
  expect(mocks.delete).not.toHaveBeenCalled();
  expect(component.emitted("reload")).toBeUndefined();
  expect(mocks.toast).toHaveBeenCalledWith(
    expect.objectContaining({
      detail: "The loaded quote has no valid version. Reload and review before deleting.",
    }),
  );
});

it("opens rewrite quote creation and editing as account-scoped pages", async () => {
  const component = await openDelete();
  const vm = component.vm as typeof component.vm & {
    openNewRewriteQuote: () => void;
    openEditRewriteQuote: (quote: { id: number }) => void;
  };
  vm.openNewRewriteQuote();
  expect(mocks.push).toHaveBeenCalledWith({
    name: "policy-rewrite-auto-quote-new",
    params: { customerCode: "123456" },
    query: { returnTo: "/accounts/123456?tab=quotes" },
  });
  vm.openEditRewriteQuote({ id: 9 });
  expect(mocks.push).toHaveBeenCalledWith({
    name: "policy-rewrite-auto-quote-edit",
    params: { customerCode: "123456", quoteId: 9 },
    query: { returnTo: "/accounts/123456?tab=quotes" },
  });
});

it("opens the saved contract after successful rewrite review", async () => {
  const component = await openDelete();
  const vm = component.vm as typeof component.vm & {
    reviewRewriteQuote: (quote: { id: number; version: number }) => Promise<void>;
    issueRewriteQuote: (quote: { id: number; version: number }) => Promise<void>;
  };
  await vm.reviewRewriteQuote({
    id: 9,
    version: 4,
  });
  expect(mocks.review).toHaveBeenCalledWith("123456", 9, 4);
  expect(mocks.push).toHaveBeenCalledWith({
    name: "policy-rewrite-auto-detail",
    params: { customerCode: "123456", quoteId: 9 },
  });
});

it("opens rewrite issue confirmation without issuing or navigating before confirmation", async () => {
  const component = await openDelete();
  const vm = component.vm as typeof component.vm & {
    issueRewriteQuote: (quote: { id: number; version: number }) => Promise<void>;
  };
  await vm.issueRewriteQuote({ id: 9, version: 4 });
  await flushPromises();
  const dialog = component.findComponent(RewriteAutoIssueDialog);
  expect(dialog.props()).toMatchObject({
    modelValue: true,
    customerCode: "123456",
    quote: { id: 9, version: 4 },
  });
  expect(mocks.issue).not.toHaveBeenCalled();
  expect(mocks.push).not.toHaveBeenCalled();
  expect(mocks.toast).not.toHaveBeenCalled();
  dialog.vm.$emit("issued", { id: 9, transaction: { status: "confirmed" } });
  await flushPromises();
  expect(mocks.push).not.toHaveBeenCalled();
  expect(component.emitted("reload")).toEqual([["policies"]]);
  expect(mocks.toast).toHaveBeenCalledWith(
    expect.objectContaining({
      severity: "success",
      detail: "The policy was issued and its financials finalized.",
    }),
  );
});

it("reloads rewrite quotes only on explicit dialog reload without issuing or navigating", async () => {
  const component = await openDelete();
  const vm = component.vm as typeof component.vm & {
    issueRewriteQuote: (quote: { id: number; version: number }) => void;
  };
  vm.issueRewriteQuote({ id: 9, version: 4 });
  await flushPromises();
  component.findComponent(RewriteAutoIssueDialog).vm.$emit("reload");
  await flushPromises();
  expect(component.emitted("reload")).toEqual([[]]);
  expect(component.findComponent(RewriteAutoIssueDialog).props()).toMatchObject({
    modelValue: false,
  });
  expect(mocks.issue).not.toHaveBeenCalled();
  expect(mocks.push).not.toHaveBeenCalled();
});
it.each(["pending", "confirmed"])(
  "switches to policies after issue with %s financials",
  async (status) => {
    const component = await openDelete();
    const vm = component.vm as typeof component.vm & {
      issueRewriteQuote: (quote: { id: number; version: number }) => void;
    };
    vm.issueRewriteQuote({ id: 9, version: 4 });
    await flushPromises();
    component.findComponent(RewriteAutoIssueDialog).vm.$emit("issued", {
      id: 9,
      status: "issued",
      transaction: { status },
    });
    await flushPromises();
    expect(component.emitted("reload")).toEqual([["policies"]]);
    expect(mocks.push).not.toHaveBeenCalled();
    expect(component.findComponent(RewriteAutoIssueDialog).props()).toMatchObject({
      modelValue: false,
    });
  },
);
