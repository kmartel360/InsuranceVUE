import { afterEach, describe, expect, it, vi } from "vite-plus/test";
import { defineComponent, ref } from "vue";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import fixture from "@/services/__fixtures__/autoCoverageCatalogue.json";
import type { AutoCoverageCatalogue } from "@/services/autoCoverageCatalogueApi";
import { useAutoCoverageCatalogue } from "./useAutoCoverageCatalogue";

const mocks = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock("@/services/autoCoverageCatalogueApi", () => ({
  autoCoverageCatalogueApi: { get: mocks.get },
}));
let wrapper: VueWrapper;
afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
});
function open(initialDate: string) {
  const date = ref(initialDate);
  let state!: ReturnType<typeof useAutoCoverageCatalogue>;
  wrapper = mount(
    defineComponent({
      setup() {
        state = useAutoCoverageCatalogue(() => date.value);
        return () => null;
      },
    }),
  );
  return { date, state };
}
describe("coverage catalogue loading", () => {
  it("requires a date rather than using today's defaults", () => {
    const { state } = open("");
    expect(mocks.get).not.toHaveBeenCalled();
    expect(state.catalogue.value).toBeNull();
    expect(state.error.value).toContain("effective date");
  });

  it("exposes errors and allows explicit retry without a legacy fallback", async () => {
    mocks.get.mockRejectedValueOnce(new Error("network"));
    const { state } = open("2026-11-05");
    await flushPromises();
    expect(state.catalogue.value).toBeNull();
    expect(state.loading.value).toBe(false);
    expect(state.error.value).toContain("Retry");
    mocks.get.mockResolvedValue(fixture);
    state.retry();
    await flushPromises();
    expect(state.catalogue.value).toEqual(fixture);
    expect(state.error.value).toBe("");
  });

  it("clears stale definitions immediately and ignores late responses for an earlier date", async () => {
    let first!: (catalogue: AutoCoverageCatalogue) => void;
    mocks.get.mockImplementationOnce(
      () =>
        new Promise<AutoCoverageCatalogue>((resolve) => {
          first = resolve;
        }),
    );
    mocks.get.mockResolvedValueOnce({ ...fixture, coverage_effective_date: "2026-12-01" });
    const { date, state } = open("2026-11-05");
    date.value = "2026-12-01";
    expect(state.catalogue.value).toBeNull();
    expect(state.loading.value).toBe(true);
    await flushPromises();
    first(fixture as AutoCoverageCatalogue);
    await flushPromises();
    expect(state.catalogue.value?.coverage_effective_date).toBe("2026-12-01");
  });

  it("invalidating the date prevents an in-flight response from becoming usable", async () => {
    let resolve!: (catalogue: AutoCoverageCatalogue) => void;
    mocks.get.mockImplementationOnce(
      () =>
        new Promise<AutoCoverageCatalogue>((callback) => {
          resolve = callback;
        }),
    );
    const { date, state } = open("2026-11-05");
    date.value = "";
    resolve(fixture as AutoCoverageCatalogue);
    await flushPromises();
    expect(state.catalogue.value).toBeNull();
    expect(state.error.value).toContain("effective date");
  });
});
