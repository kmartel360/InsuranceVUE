<template>
  <header class="flex items-center justify-between h-16 px-5 bg-surface-0 border-b border-surface-200 shrink-0">
    <div class="flex items-center gap-3">
      <Button
        icon="pi pi-bars"
        text
        rounded
        severity="secondary"
        @click="emit('toggle-sidebar')"
      />
      <h1 class="text-base font-semibold text-surface-900 m-0">
        {{ pageTitle }}
      </h1>
    </div>

    <div class="flex items-center gap-2">
      <span class="text-sm text-surface-500">{{ auth.user?.name }}</span>
      <Avatar
        :label="avatarLabel"
        shape="circle"
        class="bg-primary text-white text-sm"
      />
    </div>
  </header>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const emit = defineEmits<{ 'toggle-sidebar': [] }>()

const route = useRoute()
const auth = useAuthStore()

const pageTitle = computed(() => (route.meta.title as string) ?? 'Dashboard')
const avatarLabel = computed(() => {
  const name = auth.user?.name ?? '?'
  return name.charAt(0).toUpperCase()
})
</script>
