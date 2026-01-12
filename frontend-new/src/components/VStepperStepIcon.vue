<script setup>
import { VStepperItem } from 'vuetify/components'

defineProps({
  complete: Boolean,
  icon: String,
  step: [String, Number]
})
</script>

<template>
  <VStepperItem
    :complete="complete"
    :value="step"
  >
    <template #icon>
      <VIcon :icon="icon" size="32" />
    </template>
    <template #default>
      <slot />
    </template>
  </VStepperItem>
</template>
