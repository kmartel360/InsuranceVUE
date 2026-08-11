<template>
  <InputText
    v-model="localValue"
    :placeholder="placeholder"
    :disabled="disabled"
    :class="inputClass"
    @update:model-value="emit('update:modelValue', $event ?? '')"
  />
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import InputText from "primevue/inputtext";

interface AddressResult {
  street: string;
  city: string;
  province: string;
  postalCode: string;
}

const props = withDefaults(
  defineProps<{
    modelValue?: string | null | undefined;
    placeholder?: string | undefined;
    disabled?: boolean | undefined;
    size?: string | undefined;
  }>(),
  {
    placeholder: "Street address",
    disabled: false,
  },
);

const emit = defineEmits<{
  "update:modelValue": [value: string];
  "address-selected": [data: AddressResult];
}>();

const localValue = ref(props.modelValue ?? "");

watch(
  () => props.modelValue,
  (val) => {
    if ((val ?? "") !== localValue.value) localValue.value = val ?? "";
  },
);

const inputClass = computed(() => (props.size === "small" ? "w-full p-inputtext-sm" : "w-full"));
</script>
