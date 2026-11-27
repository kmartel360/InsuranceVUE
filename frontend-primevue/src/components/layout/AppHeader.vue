<template>
  <header
    class="flex items-center h-14 px-2.5 sm:px-4 bg-surface-0 border-b border-surface-200 shrink-0 gap-2 sm:gap-3"
  >
    <!-- Left: sidebar toggle + route title -->
    <div class="flex items-center gap-2.5 shrink-0">
      <Button
        icon="pi pi-bars"
        text
        size="small"
        severity="secondary"
        class="h-8! w-8! rounded!"
        aria-label="Toggle navigation sidebar"
        v-tooltip.bottom="'Toggle sidebar'"
        @click="emit('toggle-sidebar')"
      />
      <span class="h-4 w-px bg-surface-200 hidden md:block" aria-hidden="true" />
      <h1
        class="text-[13px] font-semibold tracking-tight text-surface-900 m-0 hidden md:block whitespace-nowrap"
      >
        {{ pageTitle }}
      </h1>
    </div>

    <!-- Centre: global client / member / policy search -->
    <div class="flex-1 flex justify-center px-1 sm:px-4 min-w-0">
      <div class="w-full max-w-xl">
        <GlobalSearch />
      </div>
    </div>

    <!-- Right: theme toggle + user identity -->
    <div class="flex items-center gap-2 shrink-0">
      <Button
        :icon="isDark ? 'pi pi-sun' : 'pi pi-moon'"
        text
        size="small"
        severity="secondary"
        class="h-8! w-8! rounded!"
        :aria-label="isDark ? 'Switch to light mode' : 'Switch to dark mode'"
        v-tooltip.bottom="isDark ? 'Switch to light mode' : 'Switch to dark mode'"
        @click="toggle"
      />
      <span class="h-4 w-px bg-surface-200 hidden sm:block" aria-hidden="true" />
      <div class="flex items-center gap-2 pl-0.5">
        <span class="text-xs font-medium text-surface-600 hidden sm:block max-w-[140px] truncate">
          {{ auth.user?.username }}
        </span>
        <div
          class="flex h-7 w-7 shrink-0 items-center justify-center rounded-[2px] border border-surface-200 bg-surface-100 text-xs font-semibold text-surface-700 select-none"
          :title="auth.user?.username"
          aria-hidden="true"
        >
          {{ avatarLabel }}
        </div>
      </div>
    </div>
  </header>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { useRoute } from "vue-router";
import { useAuthStore } from "@/stores/auth";
import { useTheme } from "@/composables/useTheme";
import GlobalSearch from "@/components/ui/GlobalSearch.vue";

const emit = defineEmits<{ "toggle-sidebar": [] }>();

const route = useRoute();
const auth = useAuthStore();
const { isDark, toggle } = useTheme();

const pageTitle = computed(() => (route.meta.title as string) ?? "Dashboard");
const avatarLabel = computed(() => {
  const name = auth.user?.username ?? "?";
  return name.charAt(0).toUpperCase();
});
</script>
