import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import UnderwritingManualsPage from "./UnderwritingManualsPage.vue";
import {
  underwritingManualsApi,
  type UnderwritingManual,
} from "@/services/underwritingManualsApi";
import { insuranceCompaniesApi } from "@/services/insuranceCompaniesApi";

vi.mock("@/services/underwritingManualsApi", async (importOriginal) => {
  const actual =
    await importOriginal<typeof import("@/services/underwritingManualsApi")>();
  return {
    ...actual,
    underwritingManualsApi: {
      ...actual.underwritingManualsApi,
      list: vi.fn(),
      scan: vi.fn(),
      reindex: vi.fn(),
      update: vi.fn(),
      delete: vi.fn(),
    },
  };
});

vi.mock("@/services/insuranceCompaniesApi", () => ({
  insuranceCompaniesApi: {
    list: vi.fn(),
  },
}));

const sampleManual = (overrides: Partial<UnderwritingManual> = {}): UnderwritingManual => ({
  id: 1,
  insurance_company_id: 10,
  insurance_company_name: "Aviva Insurance Company of Canada",
  carrier_name: "Aviva",
  line_category: "property",
  line_category_label: "Property / Habitational",
  title: "Aviva ON Habitational Manual",
  edition: "2026-01",
  effective_date: "2026-01-01",
  original_filename: "aviva_property_2026.pdf",
  stored_filename: "aviva_property_2026_abcd1234.pdf",
  file_size: 2_500_000,
  file_exists: true,
  page_count: 145,
  chunk_count: 210,
  is_active: true,
  notes: null,
  uploaded_by: "admin@example.com",
  last_indexed_at: "2026-11-29T07:00:00",
  created_at: "2026-11-29T07:00:00",
  updated_at: "2026-11-29T07:00:00",
  view_url: "/api/assistant/manuals/1/view",
  admin_file_url: "/api/admin/underwriting-manuals/1/file",
  ...overrides,
});

let wrapper: VueWrapper | undefined;

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(insuranceCompaniesApi.list).mockResolvedValue([]);
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    value: vi.fn().mockImplementation((query: string) => ({
      matches: false,
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  });
});

afterEach(() => {
  wrapper?.unmount();
  wrapper = undefined;
});

describe("UnderwritingManualsPage", () => {
  it("renders summary KPIs, untracked folder banner, and triggers folder scan + active toggle", async () => {
    vi.mocked(underwritingManualsApi.list).mockResolvedValue({
      manuals: [
        sampleManual(),
        sampleManual({
          id: 2,
          carrier_name: "CAA",
          line_category: "personal_auto",
          line_category_label: "Personal Auto",
          title: "CAA ON Auto Manual",
          page_count: 95,
          chunk_count: 120,
        }),
      ],
      untracked_files: [
        {
          filename: "pembridge_home.pdf",
          file_size: 1_200_000,
          inferred_carrier: "Pembridge",
          inferred_line_category: "property",
          inferred_title: "pembridge home",
        },
      ],
      summary: {
        total_manuals: 2,
        active_manuals: 2,
        total_pages: 240,
        total_chunks: 330,
        untracked_count: 1,
        manuals_dir: "/app/docs/uw",
      },
    });
    vi.mocked(underwritingManualsApi.scan).mockResolvedValue({
      imported_count: 1,
      manuals: [],
      errors: [],
      index_stats: { active_manuals: 3, total_pages: 300, total_chunks: 400 },
    });
    vi.mocked(underwritingManualsApi.update).mockResolvedValue(
      sampleManual({ is_active: false }),
    );

    wrapper = mount(UnderwritingManualsPage, {
      global: {
        plugins: [PrimeVue],
        stubs: {
          Dialog: true,
        },
      },
    });
    await flushPromises();

    expect(wrapper.text()).toContain("Aviva ON Habitational Manual");
    expect(wrapper.text()).toContain("Property / Habitational");
    expect(wrapper.text()).toContain("CAA ON Auto Manual");
    expect(wrapper.find('[data-testid="uw-untracked-banner"]').exists()).toBe(true);

    await wrapper.get('[data-testid="uw-scan-btn"]').trigger("click");
    await flushPromises();
    expect(underwritingManualsApi.scan).toHaveBeenCalledTimes(1);

    const toggleButtons = wrapper.findAll('[data-testid="uw-toggle-btn"]');
    await toggleButtons[0]!.trigger("click");
    await flushPromises();
    expect(underwritingManualsApi.update).toHaveBeenCalledWith(1, { is_active: false });
  });
});
