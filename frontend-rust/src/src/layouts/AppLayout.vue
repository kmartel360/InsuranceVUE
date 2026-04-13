<template>
  <div class="flex h-screen overflow-hidden bg-surface-ground">
    <!-- Mobile backdrop -->
    <Transition name="backdrop-fade">
      <div
        v-if="mobileDrawerOpen"
        class="fixed inset-0 bg-black/50 z-40 md:hidden"
        @click="mobileDrawerOpen = false"
      />
    </Transition>

    <!-- Sidebar -->
    <AppSidebar
      :collapsed="sidebarCollapsed"
      :mobile-open="mobileDrawerOpen"
      @close="mobileDrawerOpen = false"
    />

    <!-- Main content area -->
    <div class="flex flex-col flex-1 min-w-0 overflow-hidden">
      <!-- Top header -->
      <AppHeader @toggle-sidebar="handleToggleSidebar" />

      <!-- Page content -->
      <main class="flex-1 overflow-y-auto p-5">
        <RouterView />
      </main>
    </div>

    <!-- Global toast -->
    <Toast position="bottom-right" />

    <!-- Global confirm dialog -->
    <ConfirmDialog />
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import Toast from 'primevue/toast'
import ConfirmDialog from 'primevue/confirmdialog'
import AppSidebar from '@/components/layout/AppSidebar.vue'
import AppHeader from '@/components/layout/AppHeader.vue'

const sidebarCollapsed = ref(false)
const mobileDrawerOpen = ref(false)

function handleToggleSidebar() {
  if (window.innerWidth < 768) {
    mobileDrawerOpen.value = !mobileDrawerOpen.value
  } else {
    sidebarCollapsed.value = !sidebarCollapsed.value
  }
}
</script>

<style scoped>
.backdrop-fade-enter-active,
.backdrop-fade-leave-active {
  transition: opacity 0.25s ease;
}
.backdrop-fade-enter-from,
.backdrop-fade-leave-to {
  opacity: 0;
}
</style>
