import { afterEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, shallowMount, type VueWrapper } from "@vue/test-utils";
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

it("offers only current forms and requires replacing an obsolete assignment before saving", async () => {
  const lob: LineOfBusiness = {
    id: 2,
    name: "Commercial",
    commission_rate: 0.15,
    raw_lobs: null,
    is_active: true,
    business_segment: "commercial",
    coverage_type: null,
    coverage_template_id: 9,
  };
  mocks.list.mockResolvedValue([lob]);
  mocks.forms.mockResolvedValue([
    { id: 5, name: "Published form", published_version: 2 },
    { id: 6, name: "Unpublished form", published_version: 0 },
  ]);
  mocks.update.mockResolvedValue({
    ...lob,
    coverage_template_id: null,
    coverage_type: "commercial",
  });
  wrapper = shallowMount(LineOfBusinessPage, { global: { directives: { tooltip: () => {} } } });
  await flushPromises();
  const vm = wrapper.vm as typeof wrapper.vm & {
    coverageOptions: { group: string; items: { value: string }[] }[];
    coverageFormValue: string | null;
    formError: string;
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
  await vm.save();
  expect(mocks.update).not.toHaveBeenCalled();
  expect(vm.formError).toContain("Select a current coverage form");
  vm.coverageFormValue = "commercial";
  await vm.save();
  expect(mocks.update).toHaveBeenCalledExactlyOnceWith(
    2,
    expect.objectContaining({ coverage_type: "commercial", coverage_template_id: null }),
  );
});
