<script setup lang="ts">
import { computed, useId } from "vue";
import Select from "primevue/select";
import Button from "primevue/button";
import { orderedCompactGroups } from "./compactGroupOrder";
import type { FieldGroupStyle, FormComponent, FormField } from "@/services/commercialWizardApi";

const props = defineProps<{
  columns?: FormComponent["field_schema"]["compactColumns"];
  groups?: FieldGroupStyle[] | undefined;
  fields?: FormField[] | undefined;
}>();
const emit = defineEmits<{
  "update:columns": [value: NonNullable<FormComponent["field_schema"]["compactColumns"]>];
  "update:groups": [value: FieldGroupStyle[]];
}>();
const id = useId();
const orderedGroups = computed(() => orderedCompactGroups(props.groups ?? [], props.fields ?? []));
function moveGroup(index: number, direction: -1 | 1) {
  const groups = [...orderedGroups.value];
  const target = index + direction;
  if (target < 0 || target >= groups.length) return;
  [groups[index], groups[target]] = [groups[target]!, groups[index]!];
  emit(
    "update:groups",
    groups.map((group, order) => ({ ...group, order })),
  );
}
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
        v-for="(group, index) in orderedGroups"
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
            { label: 'Column 1', value: 'left' },
            { label: 'Column 2', value: 'right' },
            { label: 'Full width', value: 'full' },
          ]"
          option-label="label"
          option-value="value"
          class="w-40"
          @update:model-value="placeGroup(orderedGroups, index, $event)"
        />
        <div class="flex items-center gap-1">
          <Button
            icon="pi pi-arrow-up"
            text
            size="small"
            severity="secondary"
            :aria-label="`Move ${group.label || group.key} up`"
            :disabled="index === 0"
            @click="moveGroup(index, -1)"
          />
          <Button
            icon="pi pi-arrow-down"
            text
            size="small"
            severity="secondary"
            :aria-label="`Move ${group.label || group.key} down`"
            :disabled="index === orderedGroups.length - 1"
            @click="moveGroup(index, 1)"
          />
        </div>
      </div>
    </div>
    <p class="m-0 text-sm text-surface-500">
      Multiple groups can share a column. Use the arrows to set group order. Narrow screens stack
      Column 1 before Column 2; full-width groups start a new section.
    </p>
  </div>
</template>
