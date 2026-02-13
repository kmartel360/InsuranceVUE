<script setup lang="ts">
import { VStepperItem } from 'vuetify/components'

interface Props {
  complete?: boolean
  icon?: string
  step?: string | number
}

defineProps<Props>()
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
