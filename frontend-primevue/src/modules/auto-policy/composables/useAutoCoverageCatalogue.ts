import { ref, shallowRef, watch } from "vue";
import {
  autoCoverageCatalogueApi,
  type AutoCoverageCatalogue,
} from "@/services/autoCoverageCatalogueApi";

export function useAutoCoverageCatalogue(effectiveDate: () => string) {
  const catalogue = shallowRef<AutoCoverageCatalogue | null>(null);
  const loading = ref(false);
  const error = ref("");
  const revision = ref(0);
  let request = 0;
  watch(
    [effectiveDate, revision],
    async ([value]) => {
      const current = ++request;
      catalogue.value = null;
      if (!value) {
        error.value = "Choose an effective date to load the coverage catalogue.";
        loading.value = false;
        return;
      }
      loading.value = true;
      error.value = "";
      try {
        const result = await autoCoverageCatalogueApi.get(value);
        if (current === request) catalogue.value = result;
      } catch (cause: unknown) {
        if (current !== request) return;
        const response = cause as { response?: { data?: { message?: string } } };
        error.value =
          response.response?.data?.message ??
          "Could not load the coverage catalogue. Retry before saving.";
      } finally {
        if (current === request) loading.value = false;
      }
    },
    { immediate: true, flush: "sync" },
  );
  return { catalogue, loading, error, retry: () => revision.value++ };
}
