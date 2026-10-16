import { ref, onMounted, type Ref } from "vue";
import { commercialWizardApi, type FormComponent } from "@/services/commercialWizardApi";

// Module-level cache — the 8 coverage FormComponents are shared across every
// open coverage record/tab, no need to refetch per component instance.
const cache = new Map<number, FormComponent>();
const inflight = new Map<number, Promise<FormComponent>>();

async function fetchComponent(id: number): Promise<FormComponent> {
  const cached = cache.get(id);
  if (cached) return cached;
  let promise = inflight.get(id);
  if (!promise) {
    promise = commercialWizardApi.getSectionLibraryItem(id).then((res) => {
      cache.set(id, res.data);
      inflight.delete(id);
      return res.data;
    });
    inflight.set(id, promise);
  }
  return promise;
}

/** Live-fetches a FormComponent's field_schema by id — admin edits in the
 * Component Editor are reflected on next page load, no caching beyond this
 * session's module cache. */
export function useFormComponentSchema(id: number): {
  schema: Ref<FormComponent["field_schema"] | null>;
  loading: Ref<boolean>;
  error: Ref<string | null>;
} {
  const schema = ref<FormComponent["field_schema"] | null>(null) as Ref<
    FormComponent["field_schema"] | null
  >;
  const loading = ref(true);
  const error = ref<string | null>(null);

  onMounted(async () => {
    try {
      const fc = await fetchComponent(id);
      schema.value = fc.field_schema;
    } catch (e: any) {
      error.value = e?.response?.data?.message ?? "Failed to load field schema";
    } finally {
      loading.value = false;
    }
  });

  return { schema, loading, error };
}
