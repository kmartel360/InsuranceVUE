<script setup lang="ts">
import { ref, computed } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const route = useRoute()
const sidebarCollapsed = ref(false)

const navGroups = [
  {
    label: 'Analytics',
    items: [
      { name: 'book-of-business', label: 'Book of Business', icon: BookOpenIcon, path: '/analytics/book-of-business' },
      { name: 'earnings', label: 'Earnings', icon: CurrencyDollarIcon, path: '/analytics/earnings' },
    ],
  },
  {
    label: 'Directory',
    items: [
      { name: 'contacts', label: 'Contacts', icon: UsersIcon, path: '/contacts' },
    ],
  },
]

function isActive(path: string) {
  return route.path.startsWith(path)
}
</script>

<script lang="ts">
import { h } from 'vue'

// Render-function icon components — avoids requiring Vue runtime compiler
function svgIcon(pathD: string) {
  return {
    inheritAttrs: false,
    setup(_: unknown, { attrs }: { attrs: Record<string, unknown> }) {
      return () =>
        h(
          'svg',
          {
            xmlns: 'http://www.w3.org/2000/svg',
            fill: 'none',
            viewBox: '0 0 24 24',
            'stroke-width': '1.5',
            stroke: 'currentColor',
            ...attrs,
          },
          [h('path', { 'stroke-linecap': 'round', 'stroke-linejoin': 'round', d: pathD })],
        )
    },
  }
}

const BookOpenIcon = svgIcon(
  'M12 6.042A8.967 8.967 0 0 0 6 3.75c-1.052 0-2.062.18-3 .512v14.25A8.987 8.987 0 0 1 6 18c2.305 0 4.408.867 6 2.292m0-14.25a8.966 8.966 0 0 1 6-2.292c1.052 0 2.062.18 3 .512v14.25A8.987 8.987 0 0 0 18 18a8.967 8.967 0 0 0-6 2.292m0-14.25v14.25',
)
const CurrencyDollarIcon = svgIcon(
  'M12 6v12m-3-2.818.879.659c1.171.879 3.07.879 4.242 0 1.172-.879 1.172-2.303 0-3.182C13.536 12.219 12.768 12 12 12c-.725 0-1.45-.22-2.003-.659-1.106-.879-1.106-2.303 0-3.182s2.9-.879 4.006 0l.415.33M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z',
)
const UsersIcon = svgIcon(
  'M15 19.128a9.38 9.38 0 0 0 2.625.372 9.337 9.337 0 0 0 4.121-.952 4.125 4.125 0 0 0-7.533-2.493M15 19.128v-.003c0-1.113-.285-2.16-.786-3.07M15 19.128v.106A12.318 12.318 0 0 1 8.624 21c-2.331 0-4.512-.645-6.374-1.766l-.001-.109a6.375 6.375 0 0 1 11.964-3.07M12 6.375a3.375 3.375 0 1 1-6.75 0 3.375 3.375 0 0 1 6.75 0Zm8.25 2.25a2.625 2.625 0 1 1-5.25 0 2.625 2.625 0 0 1 5.25 0Z',
)
const ChevronLeftIcon = svgIcon('M15.75 19.5 8.25 12l7.5-7.5')
const ChevronRightIcon = svgIcon('m8.25 4.5 7.5 7.5-7.5 7.5')
</script>

<template>
  <div class="flex h-screen bg-gray-50 overflow-hidden">
    <!-- Sidebar -->
    <aside
      :class="[
        'flex flex-col bg-white border-r border-gray-200 transition-all duration-200 shrink-0',
        sidebarCollapsed ? 'w-14' : 'w-56',
      ]"
    >
      <!-- Logo -->
      <div class="flex items-center h-14 px-3 border-b border-gray-200 shrink-0">
        <div class="flex items-center gap-2.5 min-w-0">
          <div class="w-7 h-7 rounded-md bg-blue-600 flex items-center justify-center shrink-0">
            <span class="text-white text-xs font-bold">IC</span>
          </div>
          <span v-if="!sidebarCollapsed" class="font-semibold text-gray-900 text-sm truncate">
            Insurance CM
          </span>
        </div>
      </div>

      <!-- Nav groups -->
      <nav class="flex-1 overflow-y-auto py-3 px-2 space-y-4">
        <div v-for="group in navGroups" :key="group.label">
          <p
            v-if="!sidebarCollapsed"
            class="px-2 mb-1 text-[10px] font-semibold text-gray-400 uppercase tracking-wider"
          >
            {{ group.label }}
          </p>
          <div class="space-y-0.5">
            <RouterLink
              v-for="item in group.items"
              :key="item.name"
              :to="item.path"
              :title="sidebarCollapsed ? item.label : undefined"
              :class="[
                'flex items-center gap-2.5 px-2 py-1.5 rounded-md text-sm transition-colors',
                isActive(item.path)
                  ? 'bg-blue-50 text-blue-700 font-medium'
                  : 'text-gray-700 hover:bg-gray-100',
              ]"
            >
              <component
                :is="item.icon"
                :class="[
                  'w-4 h-4 shrink-0',
                  isActive(item.path) ? 'text-blue-600' : 'text-gray-500',
                ]"
              />
              <span v-if="!sidebarCollapsed" class="truncate">{{ item.label }}</span>
            </RouterLink>
          </div>
        </div>
      </nav>

      <!-- Footer: user + collapse toggle -->
      <div class="border-t border-gray-200 p-2 space-y-1 shrink-0">
        <!-- User -->
        <div v-if="!sidebarCollapsed" class="flex items-center gap-2 px-2 py-1.5 rounded-md">
          <div class="w-6 h-6 rounded-full bg-blue-100 flex items-center justify-center shrink-0">
            <span class="text-blue-700 text-xs font-semibold">
              {{ auth.user?.email?.charAt(0).toUpperCase() ?? 'U' }}
            </span>
          </div>
          <span class="text-xs text-gray-600 truncate">{{ auth.user?.email ?? 'Loading…' }}</span>
        </div>

        <!-- Collapse button -->
        <button
          class="w-full flex items-center justify-center gap-2 px-2 py-1.5 text-xs text-gray-500 hover:bg-gray-100 rounded-md transition-colors"
          @click="sidebarCollapsed = !sidebarCollapsed"
        >
          <component :is="sidebarCollapsed ? ChevronRightIcon : ChevronLeftIcon" class="w-4 h-4" />
          <span v-if="!sidebarCollapsed">Collapse</span>
        </button>
      </div>
    </aside>

    <!-- Main content -->
    <div class="flex-1 flex flex-col overflow-hidden">
      <!-- Top bar -->
      <header class="h-14 bg-white border-b border-gray-200 flex items-center px-5 shrink-0">
        <h2 class="text-sm font-medium text-gray-500">
          Insurance Client Management &nbsp;·&nbsp;
          <span class="text-gray-900 font-semibold">frappe-ui</span>
        </h2>
      </header>

      <!-- Page content -->
      <main class="flex-1 overflow-y-auto p-5">
        <RouterView />
      </main>
    </div>
  </div>
</template>
