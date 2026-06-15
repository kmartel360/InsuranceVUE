<template>
  <div>
    <!-- Section header (always shown) -->
    <div
      class="flex items-center justify-between px-4 py-2.5 bg-surface-50 border border-surface-200 rounded-t-lg"
      :class="{
        'rounded-b-lg': section.collapsible && collapsed,
        'cursor-pointer select-none': section.collapsible,
      }"
      @click="section.collapsible && toggleCollapse()"
    >
      <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider">{{
        section.label
      }}</span>
      <i
        v-if="section.collapsible"
        :class="['pi', collapsed ? 'pi-chevron-down' : 'pi-chevron-up', 'text-surface-400 text-xs']"
      />
    </div>

    <!-- Fields grid -->
    <div
      v-show="!collapsed"
      class="grid grid-cols-12 gap-4 p-4 border border-t-0 border-surface-200 rounded-b-lg"
    >
      <DynamicCoverageField
        v-for="field in visibleFields"
        :key="field.key"
        :field="field"
        :model-value="sectionData[field.key]"
        @update:model-value="onFieldUpdate(field.key, $event)"
      />

      <div v-if="visibleFields.length === 0" class="col-span-12 text-sm text-surface-400 py-2">
        No fields in this section.
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from "vue";
import type { CoverageSectionDef } from "@/services/coverageSchemaApi";
import DynamicCoverageField from "./DynamicCoverageField.vue";

const props = defineProps<{
  section: CoverageSectionDef;
  sectionData: Record<string, unknown>;
}>();

const emit = defineEmits<{
  "update:sectionData": [data: Record<string, unknown>];
}>();

const collapsed = ref(false);

function toggleCollapse() {
  collapsed.value = !collapsed.value;
}

// Only show fields whose show_if condition is satisfied (or have no condition)
const visibleFields = computed(() => {
  return props.section.fields.filter((field) => {
    if (!field.show_if) return true;
    const conditionValue = props.sectionData[field.show_if.field];
    return conditionValue === field.show_if.value;
  });
});

function onFieldUpdate(key: string, value: unknown) {
  emit("update:sectionData", { ...props.sectionData, [key]: value });
}
</script>
