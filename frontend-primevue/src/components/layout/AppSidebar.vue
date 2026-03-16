<template>
  <aside
    :class="[
      'flex flex-col h-full bg-surface-0 border-r border-surface-200 transition-all duration-200 shrink-0',
      collapsed ? 'w-[68px]' : 'w-[260px]',
    ]"
  >
    <!-- Logo -->
    <div class="flex items-center gap-3 px-4 h-16 border-b border-surface-200">
      <div class="w-8 h-8 rounded-lg bg-primary flex items-center justify-center shrink-0">
        <i class="pi pi-shield text-white text-sm" />
      </div>
      <span v-if="!collapsed" class="font-semibold text-surface-900 truncate">
        InsureManager
      </span>
    </div>

    <!-- Navigation -->
    <nav class="flex-1 overflow-y-auto py-3">
      <ul class="list-none m-0 p-0 space-y-0.5 px-2">
        <li v-for="item in navItems" :key="item.to">
          <RouterLink
            :to="item.to"
            custom
            v-slot="{ navigate, isActive }"
          >
            <button
              @click="navigate"
              :class="[
                'w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors cursor-pointer border-none bg-transparent',
                isActive
                  ? 'bg-primary text-white'
                  : 'text-surface-600 hover:bg-surface-100 hover:text-surface-900',
              ]"
            >
              <i :class="['pi', item.icon, 'text-base shrink-0']" />
              <span v-if="!collapsed" class="truncate">{{ item.label }}</span>
            </button>
          </RouterLink>
        </li>
      </ul>
    </nav>

    <!-- User / logout -->
    <div class="border-t border-surface-200 p-3">
      <button
        @click="handleLogout"
        :class="[
          'w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors cursor-pointer border-none bg-transparent',
          'text-surface-600 hover:bg-red-50 hover:text-red-600',
        ]"
      >
        <i class="pi pi-sign-out text-base shrink-0" />
        <span v-if="!collapsed">Sign out</span>
      </button>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

defineProps<{ collapsed: boolean }>()

const router = useRouter()
const auth = useAuthStore()

const navItems = [
  { label: 'Clients',     to: '/clients',     icon: 'pi-users'       },
  { label: 'Policies',    to: '/policies',    icon: 'pi-file'        },
  { label: 'Commissions', to: '/commissions', icon: 'pi-percentage'  },
  { label: 'Reports',     to: '/reports',     icon: 'pi-chart-bar'   },
]

async function handleLogout() {
  auth.logout()
  await router.push('/login')
}
</script>
