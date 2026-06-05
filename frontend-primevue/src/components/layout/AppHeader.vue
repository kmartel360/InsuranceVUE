<template>
  <header class="flex items-center h-16 px-5 bg-surface-0 border-b border-surface-200 shrink-0 gap-3">
    <!-- Left: sidebar toggle + page title -->
    <div class="flex items-center gap-2 shrink-0">
      <Button
        icon="pi pi-bars"
        text
        rounded
        severity="secondary"
        @click="emit('toggle-sidebar')"
      />
      <h1 class="text-sm font-semibold text-surface-700 m-0 hidden md:block whitespace-nowrap">
        {{ pageTitle }}
      </h1>
    </div>

    <!-- Centre: global client search -->
    <div class="flex-1 flex justify-center px-4">
      <div class="w-full max-w-xl">
        <GlobalSearch />
      </div>
    </div>

    <!-- Right: theme toggle + user info -->
    <div class="flex items-center gap-2 shrink-0">
      <Button
        :icon="isDark ? 'pi pi-sun' : 'pi pi-moon'"
        text
        rounded
        severity="secondary"
        v-tooltip.bottom="isDark ? 'Switch to light mode' : 'Switch to dark mode'"
        @click="toggle"
      />
      <span class="text-sm text-surface-500 hidden sm:block">{{ auth.user?.username }}</span>
      <Avatar
        :label="avatarLabel"
        shape="circle"
        class="bg-primary text-white text-sm shrink-0"
      />
    </div>
  </header>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useTheme } from '@/composables/useTheme'
import GlobalSearch from '@/components/ui/GlobalSearch.vue'

const emit = defineEmits<{ 'toggle-sidebar': [] }>()

const route = useRoute()
const auth = useAuthStore()
const { isDark, toggle } = useTheme()

const pageTitle = computed(() => (route.meta.title as string) ?? 'Dashboard')
const avatarLabel = computed(() => {
  const name = auth.user?.username ?? '?'
  return name.charAt(0).toUpperCase()
})
</script>
