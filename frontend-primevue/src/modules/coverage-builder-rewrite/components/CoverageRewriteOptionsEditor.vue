<script setup lang="ts">
import InputText from "primevue/inputtext";
import Button from "primevue/button";
import type { CoverageOption } from "../services/coverageBuilderApi";

const options = defineModel<CoverageOption[]>({ required: true });
const props = withDefaults(defineProps<{ locked?: Set<string>; context?: string }>(), {
  locked: () => new Set<string>(),
  context: "",
});
const name = (index: number) =>
  props.context ? `${props.context} option ${index + 1}` : `Option ${index + 1}`;
function patch(index: number, change: Partial<CoverageOption>) {
  options.value = options.value.map((option, i) =>
    i === index ? { ...option, ...change } : option,
  );
}
function add() {
  options.value = [...options.value, { id: crypto.randomUUID(), label: "", value: "" }];
}
function remove(index: number) {
  options.value = options.value.filter((_, i) => i !== index);
}
</script>
<template>
  <div>
    <div v-for="(option, oi) in options" :key="option.id" class="space-y-1 mb-3">
      <InputText
        :model-value="option.label"
        :aria-label="`${name(oi)} label`"
        placeholder="Label"
        class="w-full"
        size="small"
        @update:model-value="patch(oi, { label: $event ?? '' })"
      />
      <div class="flex gap-1">
        <InputText
          :model-value="option.value"
          :disabled="locked.has(option.id)"
          :aria-label="`${name(oi)} value`"
          placeholder="Stored value"
          class="w-full min-w-0"
          size="small"
          @update:model-value="patch(oi, { value: $event ?? '' })"
        /><Button
          icon="pi pi-times"
          :aria-label="`Remove ${name(oi).replace(/^Option/, 'option')}`"
          text
          severity="danger"
          @click="remove(oi)"
        />
      </div>
    </div>
    <Button label="Add option" icon="pi pi-plus" text size="small" @click="add" />
  </div>
</template>
