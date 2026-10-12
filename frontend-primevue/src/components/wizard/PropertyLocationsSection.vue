<template>
  <div class="flex flex-col gap-4">
    <PropertyLocationCard
      v-for="(loc, idx) in modelValue"
      :key="loc.id ?? `new-${idx}`"
      :model-value="modelValue[idx]"
      :index="idx"
      @update:modelValue="(val) => updateAt(idx, val)"
      @remove="removeAt(idx)"
    />
    <Button label="Add Location" icon="pi pi-plus" outlined @click="addLocation" />
  </div>
</template>

<script setup lang="ts">
import Button from "primevue/button";
import PropertyLocationCard from "@/modules/commercial-coverage-v2/components/PropertyLocationCard.vue";

const props = defineProps<{ modelValue: Record<string, any>[] }>();
const emit = defineEmits<{
  "update:modelValue": [value: Record<string, any>[]];
}>();

function addLocation() {
  emit("update:modelValue", [...(props.modelValue ?? []), {}]);
}

function removeAt(idx: number) {
  const next = [...(props.modelValue ?? [])];
  next.splice(idx, 1);
  emit("update:modelValue", next);
}

function updateAt(idx: number, val: Record<string, any>) {
  const next = [...(props.modelValue ?? [])];
  next[idx] = val;
  emit("update:modelValue", next);
}
</script>
