<script setup lang="ts">
import { useId } from "vue";
import RadioButton from "primevue/radiobutton";
import Button from "primevue/button";

const props = defineProps<{
  modelValue: boolean | null;
  label: string;
  readonly?: boolean;
}>();
const emit = defineEmits<{ "update:modelValue": [value: boolean | null] }>();
const id = useId();
const choices = [
  { label: "Yes", value: true },
  { label: "No", value: false },
];
function update(value: boolean | null) {
  if (!props.readonly) emit("update:modelValue", value);
}
</script>

<template>
  <div role="radiogroup" :aria-label="label" class="flex flex-wrap items-center gap-x-3 gap-y-1">
    <span v-for="choice in choices" :key="choice.label" class="inline-flex items-center gap-1.5">
      <RadioButton
        :input-id="`${id}-${choice.label}`"
        :name="id"
        :value="choice.value"
        :model-value="modelValue"
        :disabled="readonly"
        size="small"
        @update:model-value="update($event)"
      />
      <label :for="`${id}-${choice.label}`" class="text-sm text-surface-700">{{
        choice.label
      }}</label>
    </span>
    <Button
      v-if="modelValue !== null && !readonly"
      label="Clear"
      :aria-label="`Clear ${label}`"
      text
      size="small"
      @click="update(null)"
    />
  </div>
</template>
