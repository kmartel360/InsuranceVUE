<script setup>
import { VStepper, VStepperHeader } from 'vuetify/components'

defineProps({
  modelValue: [Number, String],
  items: Array,
  altLabels: Boolean,
  hideActions: Boolean,
  class: String
})

defineEmits(['update:modelValue'])
</script>

<template>
  <VStepper
    :model-value="modelValue"
    :alt-labels="altLabels"
    :hide-actions="hideActions"
    :class="class"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <VStepperHeader>
      <slot />
    </VStepperHeader>
  </VStepper>
</template>
