import { ref, watch, type Ref } from "vue";

/**
 * Keeps a local editable copy of a v-model object in sync both ways, without
 * fighting the parent's own reassignments. Used by every coverage category
 * section component (same pattern as CoverageStep.vue's wizard local/watch).
 */
export function useCategorySync(
  props: { modelValue: Record<string, any> },
  emit: (event: "update:modelValue", value: Record<string, any>) => void,
  defaults: Record<string, any>,
): Ref<Record<string, any>> {
  const local = ref<Record<string, any>>({ ...defaults, ...(props.modelValue || {}) });

  let syncing = false;

  watch(
    () => props.modelValue,
    (newVal) => {
      if (syncing) return;
      if (newVal) Object.assign(local.value, newVal);
    },
    { deep: true },
  );

  watch(
    local,
    (newVal) => {
      syncing = true;
      emit("update:modelValue", { ...newVal });
      setTimeout(() => {
        syncing = false;
      }, 0);
    },
    { deep: true },
  );

  return local;
}
