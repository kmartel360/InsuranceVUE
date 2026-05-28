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

    <div class="flex flex-col flex-1 min-w-0 overflow-hidden">
      <!-- Top header -->
      <AppHeader @toggle-sidebar="handleToggleSidebar" />

      <!-- Open-tab strip -->
      <AppTabBar />

      <!-- Page content -->
      <main class="flex-1 overflow-y-auto p-5">
        <RouterView v-slot="{ Component, route }">
          <keep-alive :max="15">
            <component :is="Component" :key="route.fullPath" />
          </keep-alive>
        </RouterView>
      </main>
    </div>

    <!-- Global toast -->
    <Toast position="bottom-right" />

    <!-- Global confirm dialog -->
    <ConfirmDialog />
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import Toast from 'primevue/toast'
import ConfirmDialog from 'primevue/confirmdialog'
import AppSidebar from '@/components/layout/AppSidebar.vue'
import AppHeader from '@/components/layout/AppHeader.vue'
import AppTabBar from '@/components/layout/AppTabBar.vue'
import { useTabStore } from '@/stores/tabs'

const sidebarCollapsed = ref(false)
const mobileDrawerOpen = ref(false)
const route = useRoute()
const tabStore = useTabStore()

function handleToggleSidebar() {
  if (window.innerWidth < 768) {
    mobileDrawerOpen.value = !mobileDrawerOpen.value
  } else {
    sidebarCollapsed.value = !sidebarCollapsed.value
  }
}

// Icon hints for common routes
const routeIcons: Record<string, string> = {
  'new-tab':           'pi-plus',
  dashboard:           'pi-home',
  clients:         'pi-users',
  'client-detail': 'pi-user',
  prospects:       'pi-user-plus',
  contacts:        'pi-address-book',
  activities:      'pi-list-check',
  policies:        'pi-file',
  renewals:        'pi-calendar',
  commissions:     'pi-percentage',
  earnings:        'pi-chart-line',
  admin:           'pi-cog',
  'auto-coverage': 'pi-car',
  'commercial-coverage': 'pi-building',
  'dynamic-coverage': 'pi-th-large',
}

// Register every navigation — reuse current tab unless a new tab was requested
watch(
  () => route.fullPath,
  () => {
    if (!route.name) return           // skip non-named routes (404, etc.)
    const name = String(route.name)
    const isDashboard = name === 'dashboard'
    const tab = {
      key: route.fullPath,
      path: route.fullPath,
      title: String(route.meta.title ?? 'Page'),
      icon: routeIcons[name] ?? 'pi-file',
      closable: !isDashboard,
    }

    // 1. Path already has an open tab — just activate it
    const existing = tabStore.tabs.find(t => t.key === route.fullPath)
    if (existing) {
      tabStore.activeKey = route.fullPath
      tabStore.pendingNewTab = false
      return
    }

    // 2. No tabs yet, or a new tab was explicitly requested
    if (tabStore.tabs.length === 0 || tabStore.pendingNewTab) {
      tabStore.openInNewTab(tab)
      tabStore.pendingNewTab = false
      return
    }

    // 3. Normal navigation — replace the current tab in-place
    tabStore.replaceCurrentTab(tab)
  },
  { immediate: true }
)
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

