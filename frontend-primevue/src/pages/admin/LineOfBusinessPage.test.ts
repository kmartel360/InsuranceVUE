import { afterEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, shallowMount, type VueWrapper } from "@vue/test-utils";
import { createPinia } from "pinia";
import LineOfBusinessPage from "./LineOfBusinessPage.vue";
import type { LineOfBusiness } from "@/services/organizationsApi";

const mocks = vi.hoisted(() => ({ list: vi.fn(), forms: vi.fn(), update: vi.fn() }));
vi.mock("@/services/organizationsApi", () => ({
  lobApi: { list: mocks.list, update: mocks.update },
}));
vi.mock("@/modules/coverage-builder-rewrite/services/formsApi", () => ({
  formsApi: { list: mocks.forms },
}));

let wrapper: VueWrapper | undefined;
afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
});

it("offers coded forms and published Coverage Builder Rewrite forms", async () => {
  const lob: LineOfBusiness = {
    id: 2,
    name: "Commercial",
    commission_rate: 0.15,
    raw_lobs: null,
    is_active: true,
    business_segment: "commercial",
    coverage_type: null,
  };
  mocks.list.mockResolvedValue([lob]);
  mocks.forms.mockResolvedValue([
    { id: 5, name: "Published form", published_version: 2 },
    { id: 6, name: "Unpublished form", published_version: 0 },
  ]);
  mocks.update.mockResolvedValue({
    ...lob,
    coverage_type: "commercial",
  });
  wrapper = shallowMount(LineOfBusinessPage, {
    global: { plugins: [createPinia()], directives: { tooltip: () => {} } },
  });
  await flushPromises();
  const vm = wrapper.vm as typeof wrapper.vm & {
    coverageOptions: { group: string; items: { value: string }[] }[];
    coverageFormValue: string | null;
    openEdit: (item: LineOfBusiness) => void;
    save: () => Promise<void>;
  };
  expect(vm.coverageOptions.flatMap((group) => group.items.map((item) => item.value))).toEqual([
    "auto",
    "home",
    "commercial",
    "garage_auto",
    "rewrite-form:5",
  ]);
  vm.openEdit(lob);
  expect(vm.coverageFormValue).toBeNull();
  vm.coverageFormValue = "commercial";
  await vm.save();
  expect(mocks.update).toHaveBeenCalledExactlyOnceWith(
    2,
    expect.objectContaining({ coverage_type: "commercial" }),
  );
});
