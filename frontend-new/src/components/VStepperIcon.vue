<script setup lang="ts">
import { VStepper, VStepperHeader } from 'vuetify/components'

interface Props {
  modelValue?: number | string
  items?: Array<unknown>
  altLabels?: boolean
  hideActions?: boolean
  customClass?: string
}

defineProps<Props>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: number | string): void
}>()

function handleUpdate(value: unknown): void {
  emit('update:modelValue', value as number | string)
}

</script>

<template>
  <VStepper
    :model-value="modelValue"
    :alt-labels="altLabels"
    :hide-actions="hideActions"
    :class="customClass"
    @update:model-value="handleUpdate"
  >
    <VStepperHeader>
      <slot />
    </VStepperHeader>
  </VStepper>
</template>
