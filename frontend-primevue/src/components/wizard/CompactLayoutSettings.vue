<script setup lang="ts">
import { useId } from "vue";
import Select from "primevue/select";
import type { FieldGroupStyle, FormComponent } from "@/services/commercialWizardApi";

defineProps<{
  columns?: FormComponent["field_schema"]["compactColumns"];
  groups?: FieldGroupStyle[] | undefined;
}>();
const emit = defineEmits<{
  "update:columns": [value: NonNullable<FormComponent["field_schema"]["compactColumns"]>];
  "update:groups": [value: FieldGroupStyle[]];
}>();
const id = useId();
function placeGroup(
  groups: FieldGroupStyle[],
  index: number,
  placement: NonNullable<FieldGroupStyle["placement"]>,
) {
  emit(
    "update:groups",
    groups.map((group, i) => (i === index ? { ...group, placement } : group)),
  );
}
</script>

<template>
  <div class="space-y-3">
    <div>
      <label
        :for="`${id}-columns`"
        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
        >Columns</label
      >
      <Select
        :input-id="`${id}-columns`"
        :model-value="columns ?? 'auto'"
        :options="[
          { label: 'Auto', value: 'auto' },
          { label: 'One', value: 'one' },
          { label: 'Two', value: 'two' },
        ]"
        option-label="label"
        option-value="value"
        class="w-full"
        @update:model-value="emit('update:columns', $event)"
      />
    </div>
    <div v-if="groups?.length" class="space-y-2">
      <div
        v-for="(group, index) in groups"
        :key="group.key"
        class="flex flex-wrap items-center gap-3"
      >
        <label :for="`${id}-group-${index}`" class="min-w-0 flex-1 text-sm text-surface-700">{{
          group.label || group.key
        }}</label>
        <Select
          :input-id="`${id}-group-${index}`"
          :model-value="group.placement ?? 'auto'"
          :disabled="columns === 'one'"
          :options="[
            { label: 'Auto', value: 'auto' },
            { label: 'Left', value: 'left' },
            { label: 'Right', value: 'right' },
            { label: 'Full width', value: 'full' },
          ]"
          option-label="label"
          option-value="value"
          class="w-40"
          @update:model-value="placeGroup(groups, index, $event)"
        />
      </div>
    </div>
    <p class="m-0 text-sm text-surface-500">
      Assign fields to groups to arrange panels. Narrow screens stack the left column before the
      right; full-width groups start a new row.
    </p>
  </div>
</template>
