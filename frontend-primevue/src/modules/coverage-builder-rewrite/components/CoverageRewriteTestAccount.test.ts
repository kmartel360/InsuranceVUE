import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import AutoComplete from "primevue/autocomplete";
import Button from "primevue/button";
import TestAccount from "./CoverageRewriteTestAccount.vue";
import type { AccountSearchResult } from "@/services/accountsApi";
import type { SourceContext } from "../services/coverageBuilderApi";

const mocks = vi.hoisted(() => ({ search: vi.fn(), sourceContext: vi.fn() }));
vi.mock("@/services/accountsApi", () => ({ accountsApi: { search: mocks.search } }));
vi.mock("../services/coverageBuilderApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../services/coverageBuilderApi")>()),
  coverageBuilderApi: { sourceContext: mocks.sourceContext },
}));

const result = (code: string, name: string): AccountSearchResult => ({
  customer_code: code,
  customer_type: "personal",
  name,
  email: null,
  phone: null,
  city: "Ottawa",
  province: "ON",
  matching_policy: null,
});
const contextFor = (code: string, name: string): SourceContext => ({
  account: {
    customer_code: code,
    name,
    phone: null,
    email: null,
    address: { address1: null, address2: null, city: null, province: null, postal_code: null },
  },
  members: [],
  primary_insured_id: null,
});
const doe = result("DOE001", "John Doe");
const roe = result("ROE002", "Jane Roe");

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => (resolve = done));
  return { promise, resolve };
}

let wrapper: VueWrapper;
let emitted: (SourceContext | null)[];
beforeEach(() => {
  vi.resetAllMocks();
  let time = Date.now();
  vi.spyOn(Date, "now").mockImplementation(() => ++time);
  emitted = [];
  wrapper = mount(TestAccount, {
    props: {
      modelValue: null,
      "onUpdate:modelValue": (value: SourceContext | null) => {
        emitted.push(value);
        void wrapper.setProps({ modelValue: value });
      },
    },
    global: { plugins: [PrimeVue] },
  });
});
afterEach(() => {
  wrapper.unmount();
  vi.restoreAllMocks();
});

const search = () => wrapper.findComponent(AutoComplete);
const clear = () =>
  wrapper.findAllComponents(Button).find((item) => item.props("label") === "Clear");
async function pick(account: AccountSearchResult) {
  search().vm.$emit("option-select", { value: account });
  await flushPromises();
}

it("labels the account search and explains what loading an account does", () => {
  expect(wrapper.find("label").attributes("for")).toBe("test-account");
  expect(wrapper.find("#test-account").exists()).toBe(true);
  expect(wrapper.find('[role="group"]').attributes("aria-labelledby")).toBe("test-account-label");
  expect(wrapper.text()).toContain("Load an account to fill locked fields and member pickers.");
  expect(clear()).toBeUndefined();
});

it("searches by the trimmed text and shows nothing when the search fails", async () => {
  mocks.search.mockResolvedValueOnce([doe]);
  search().vm.$emit("complete", { query: " Doe " });
  await flushPromises();
  expect(mocks.search).toHaveBeenCalledWith("Doe", 8);
  expect(search().props("suggestions")).toEqual([doe]);

  mocks.search.mockRejectedValueOnce(new Error("offline"));
  search().vm.$emit("complete", { query: "Roe" });
  await flushPromises();
  expect(search().props("suggestions")).toEqual([]);
});

it("loads the chosen account and offers to clear it", async () => {
  mocks.sourceContext.mockResolvedValue(contextFor("DOE001", "John Doe"));
  await pick(doe);
  expect(mocks.sourceContext).toHaveBeenCalledWith("DOE001");
  expect(emitted).toEqual([contextFor("DOE001", "John Doe")]);
  expect(wrapper.text()).toContain("Locked fields and member pickers use John Doe.");

  await clear()!.trigger("click");
  expect(emitted.at(-1)).toBeNull();
  expect(wrapper.text()).toContain("Load an account to fill locked fields and member pickers.");
  expect(clear()).toBeUndefined();
});

it("falls back to the customer code when the account has no name", async () => {
  mocks.sourceContext.mockResolvedValue(contextFor("DOE001", ""));
  await pick(doe);
  expect(wrapper.text()).toContain("Locked fields and member pickers use DOE001.");
});

it("reports a failed load and drops any account that was loaded before", async () => {
  mocks.sourceContext.mockResolvedValueOnce(contextFor("DOE001", "John Doe"));
  await pick(doe);
  mocks.sourceContext.mockRejectedValueOnce({ message: "Account not found." });
  await pick(roe);
  expect(wrapper.text()).toContain("Account not found.");
  expect(emitted.at(-1)).toBeNull();

  mocks.sourceContext.mockResolvedValueOnce(contextFor("ROE002", "Jane Roe"));
  await pick(roe);
  expect(wrapper.text()).not.toContain("Account not found.");
  expect(emitted.at(-1)).toEqual(contextFor("ROE002", "Jane Roe"));
});

it("ignores a slow response for an account that was replaced by a later choice", async () => {
  const slow = deferred<SourceContext>();
  mocks.sourceContext.mockReturnValueOnce(slow.promise);
  mocks.sourceContext.mockResolvedValueOnce(contextFor("ROE002", "Jane Roe"));
  await pick(doe);
  expect(wrapper.text()).toContain("Loading account data…");
  await pick(roe);
  expect(emitted).toEqual([contextFor("ROE002", "Jane Roe")]);

  slow.resolve(contextFor("DOE001", "John Doe"));
  await flushPromises();
  expect(emitted).toEqual([contextFor("ROE002", "Jane Roe")]);
  expect(wrapper.text()).toContain("Jane Roe");
});

it("ignores a response that arrives after the account was cleared", async () => {
  const slow = deferred<SourceContext>();
  mocks.sourceContext.mockReturnValueOnce(slow.promise);
  await pick(doe);
  expect(clear()).toBeDefined();
  await clear()!.trigger("click");
  expect(clear()).toBeUndefined();
  expect(wrapper.text()).toContain("Load an account to fill locked fields and member pickers.");

  slow.resolve(contextFor("DOE001", "John Doe"));
  await flushPromises();
  expect(emitted).toEqual([]);
  expect(wrapper.text()).toContain("Load an account to fill locked fields and member pickers.");
});
